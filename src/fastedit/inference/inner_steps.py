"""What an edit says about its inner steps, told only when it matters (issue #227).

A step without the model can fail and the next one succeed, and then the edit is right. Told at once, "falling through to
the model" reads like a failure, although no model is asked. So the messages of an edit wait. They are told before the
model is asked, because they say why, and before an error.
"""

from __future__ import annotations

import contextlib
import contextvars
import functools
import logging
from collections.abc import Iterator

_Message = tuple[logging.Logger, str, tuple]


class InnerSteps:
    """The messages of one command that wait: those of the present edit, and those of the edits of a batch that are done."""

    def __init__(self) -> None:
        self._waiting: list[_Message] = []
        self._done: list[_Message] = []
        self.in_an_edit = False

    def add(self, logger: logging.Logger, message: str, arguments: tuple) -> None:
        self._waiting.append((logger, message, arguments))

    def tell(self, level: int = logging.WARNING) -> None:
        """Tell what the present edit said."""
        waiting, self._waiting = self._waiting, []
        for logger, message, arguments in waiting:
            logger.log(level, message, *arguments)

    def edit_is_done(self) -> None:
        """Its messages are no reason for the next edit to ask the model, but for a refusal of the whole command."""
        self._done += self._waiting
        self._waiting = []

    def edit_failed(self) -> None:
        """Tell what the present edit said. The edits before it are no reason for that."""
        self.tell()
        self._done = []

    @contextlib.contextmanager
    def held(self) -> Iterator[None]:
        """Messages of this block wait. Any exception tells them, before the caller can print it."""
        token = _current.set(self)
        try:
            yield
        except BaseException:
            self._waiting = self._done + self._waiting
            self._done = []
            self.tell()
            raise
        finally:
            _current.reset(token)


_current: contextvars.ContextVar[InnerSteps | None] = contextvars.ContextVar("fastedit_inner_steps", default=None)


def inner_step(logger: logging.Logger, message: str, *arguments: object) -> None:
    """Say that a step of an edit failed and the next one is tried. Outside of an edit that holds it, it is told at once."""
    steps = _current.get()
    if steps is None:
        logger.warning(message, *arguments)
    else:
        steps.add(logger, message, arguments)


def holds_inner_steps(merge):
    """For a merge with the arguments ``(original_code, snippet, file_path, merge_fn, ...)``, where ``merge_fn`` asks the model."""

    @functools.wraps(merge)
    def holding(original_code: str, snippet: str, file_path: str, merge_fn, *args, **kwargs):
        around = _current.get()  # the caller knows more about the outcome, and decides
        if around is not None and around.in_an_edit:  # a part of it, such as one member of a class
            return merge(original_code, snippet, file_path, merge_fn, *args, **kwargs)
        steps = around or InnerSteps()

        def asked(*call_args, **call_kwargs):
            steps.tell()
            return merge_fn(*call_args, **call_kwargs)

        token = _current.set(steps)
        steps.in_an_edit = True
        try:
            result = merge(original_code, snippet, file_path, asked, *args, **kwargs)
        except BaseException:
            steps.edit_failed()
            raise
        finally:
            steps.in_an_edit = False
            _current.reset(token)
        if around is None:
            steps.tell(logging.INFO)  # nobody waits for it, but the log of the server has it
        else:
            steps.edit_is_done()
        return result

    return holding
