"""Many training games in a few processes.

Stable-Baselines3 offers one game per process. Two things make that a bad fit here:

* **Memory.** Every process loads the whole learning library, about 1.4 GB on Windows. Twenty-four
  of them brought a 32 GB machine to its limit.
* **Waiting.** All games take one step together, so every step takes as long as the slowest game,
  and an opponent's whole turn is far slower than a single move. Several games per process even
  that out: the slow ones and the quick ones share a queue.

To the learner this looks exactly like `SubprocVecEnv`: same order, same seeds, same results.
"""

from __future__ import annotations

import multiprocessing as mp
from typing import Any, Callable, Sequence

import numpy as np
from stable_baselines3.common.vec_env.base_vec_env import CloudpickleWrapper, VecEnv


def _step(env: Any, action: int) -> tuple:
    """One step, and a fresh episode straight away if it ended the game -- what SB3 expects."""
    observation, reward, terminated, truncated, info = env.step(action)
    done, reset_info = terminated or truncated, {}
    info["TimeLimit.truncated"] = truncated and not terminated
    if done:
        info["terminal_observation"] = observation
        observation, reset_info = env.reset()
    return observation, reward, done, info, reset_info


def _answer(envs: list[Any], command: str, data: Any) -> Any:
    """`data` holds one entry per game for `step` and `reset`; otherwise it names the games."""
    if command == "step":
        return [_step(env, action) for env, action in zip(envs, data, strict=True)]
    if command == "reset":
        return [env.reset(seed=seed) for env, seed in zip(envs, data, strict=True)]
    if command == "spaces":
        return envs[0].observation_space, envs[0].action_space
    which, name, *rest = data
    chosen = [envs[i] for i in which]
    if command == "call":
        args, kwargs = rest
        return [getattr(env, name)(*args, **kwargs) for env in chosen]
    if command == "get":
        return [getattr(env, name) for env in chosen]
    if command == "has":
        return [hasattr(env, name) for env in chosen]
    if command == "set":
        for env in chosen:
            setattr(env, name, rest[0])
        return [None] * len(chosen)
    raise NotImplementedError(command)


def _worker(pipe: Any, parent_pipe: Any, wrapped: CloudpickleWrapper) -> None:
    parent_pipe.close()
    envs = [factory() for factory in wrapped.var]
    while True:
        try:
            command, data = pipe.recv()
        except (EOFError, KeyboardInterrupt):
            return
        if command == "close":
            return
        pipe.send(_answer(envs, command, data))


class GroupedVecEnv(VecEnv):
    """`len(factories)` games, shared out over `workers` processes."""

    def __init__(self, factories: Sequence[Callable[[], Any]], workers: int) -> None:
        workers = max(1, min(workers, len(factories)))
        # Neighbouring games share a process, so joining the answers restores the order.
        self._groups = [list(map(int, part))
                        for part in np.array_split(np.arange(len(factories)), workers)]
        context = mp.get_context("spawn")
        self._pipes, self._processes, self._closed = [], [], False
        for group in self._groups:
            ours, theirs = context.Pipe()
            process = context.Process(
                target=_worker, daemon=True,
                args=(theirs, ours, CloudpickleWrapper([factories[i] for i in group])))
            process.start()
            theirs.close()
            self._pipes.append(ours)
            self._processes.append(process)
        self._pipes[0].send(("spaces", None))
        super().__init__(len(factories), *self._pipes[0].recv())

    # --- playing -------------------------------------------------------------------------------

    def step_async(self, actions: np.ndarray) -> None:
        for pipe, group in zip(self._pipes, self._groups):
            pipe.send(("step", [actions[i] for i in group]))

    def step_wait(self):
        results = [result for pipe in self._pipes for result in pipe.recv()]
        observations, rewards, dones, infos, self.reset_infos = zip(*results)
        return np.stack(observations), np.array(rewards, dtype=np.float32), np.array(dones), infos

    def reset(self) -> np.ndarray:
        for pipe, group in zip(self._pipes, self._groups):
            pipe.send(("reset", [self._seeds[i] for i in group]))
        results = [result for pipe in self._pipes for result in pipe.recv()]
        observations, self.reset_infos = zip(*results)
        self._reset_seeds()
        self._reset_options()
        return np.stack(observations)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        for pipe in self._pipes:
            pipe.send(("close", None))
        for process in self._processes:
            process.join()

    # --- asking the games something ------------------------------------------------------------

    def _ask(self, command: str, indices: Any, *data: Any) -> list[Any]:
        """Send to every process that owns one of the games, then put the answers in order."""
        wanted = list(self._get_indices(indices))
        asked = []
        for pipe, group in zip(self._pipes, self._groups):
            mine = [i for i in group if i in wanted]
            if mine:
                pipe.send((command, ([i - group[0] for i in mine], *data)))
                asked.append((pipe, mine))
        answers = {}
        for pipe, mine in asked:
            answers.update(zip(mine, pipe.recv()))
        return [answers[i] for i in wanted]

    def env_method(self, method_name: str, *method_args, indices=None, **method_kwargs):
        return self._ask("call", indices, method_name, method_args, method_kwargs)

    def get_attr(self, attr_name: str, indices=None) -> list[Any]:
        return self._ask("get", indices, attr_name)

    def set_attr(self, attr_name: str, value: Any, indices=None) -> None:
        self._ask("set", indices, attr_name, value)

    def has_attr(self, attr_name: str) -> bool:
        return all(self._ask("has", None, attr_name))

    def env_is_wrapped(self, wrapper_class, indices=None) -> list[bool]:
        return [False for _ in self._get_indices(indices)]  # nothing here wraps a game
