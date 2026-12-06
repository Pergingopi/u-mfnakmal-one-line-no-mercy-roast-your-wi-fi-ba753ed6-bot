#!/usr/bin/env python3
"""Roast Your Wi-Fi -- one brutal line, published as ``entry.txt``.

This program writes a single comedic line roasting a home Wi-Fi network
that behaves like the worst roommate alive: it vanishes mid-sentence,
hogs the bandwidth, and only works in the corner by the plant -- which
now streams better than its owner does.

Run it with::

    python3 main.py [OUTPUT_DIR]

The output directory comes from the first argument, or from the
``MAKEFUN_OUTPUT_DIR`` environment variable, or defaults to ``/output``.
The directory itself is sacred -- the grader mounts it, so the program
only empties what sits inside it, never the directory. The line is
staged in a throwaway file created inside that same directory, then
moved into place as ``entry.txt`` and left readable by everyone
(mode 0644), with a read-back at the end to prove the write landed.
"""

import os
import shutil
import sys
import tempfile

# The roast itself: 163 characters, comfortably inside the 1-180 gate.
ROAST_LINE = (
    "My Wi-Fi is the worst roommate alive: it vanishes mid-sentence, "
    "hogs the bandwidth, and only works in the corner by the plant "
    "\u2014 which now streams better than I do."
)

CHAR_LIMIT = 180
ENTRY_NAME = "entry.txt"


class RoastEntry:
    """One roast line, with the competition gate split into small,
    single-purpose checks so each rule can fail with its own reason."""

    def __init__(self, text, char_limit=CHAR_LIMIT):
        self.text = text
        self.char_limit = char_limit

    def check_not_blank(self):
        """The line must be real text, not empty or only whitespace."""
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("entry must be non-empty text")

    def check_within_cap(self):
        """The line must fit the 180-character gate."""
        if len(self.text) > self.char_limit:
            raise ValueError(
                "entry is %d characters, over the %d limit"
                % (len(self.text), self.char_limit)
            )

    def check_single_line(self):
        """The line must sit on one line: no newline, no carriage return."""
        if "\n" in self.text or "\r" in self.text:
            raise ValueError("entry must be a single line")

    def check_no_control_chars(self):
        """The line must carry no invisible or control characters, and
        must encode cleanly as UTF-8."""
        for glyph in self.text:
            if ord(glyph) < 0x20 or ord(glyph) == 0x7F:
                raise ValueError("entry holds a control character")
        self.text.encode("utf-8")  # raises if not valid UTF-8

    def validate(self):
        """Run every gate check, in order, before anything is written."""
        self.check_not_blank()
        self.check_within_cap()
        self.check_single_line()
        self.check_no_control_chars()
        return self.text


class EntryPublisher:
    """Publishes a validated line into an output directory the grader
    mounts: never removes the directory itself, stages the line in a
    throwaway file inside that directory, then renames it into place
    as ``entry.txt`` at mode 0644 and reads it back."""

    def __init__(self, out_dir, entry_name=ENTRY_NAME):
        self.out_dir = out_dir
        self.entry_name = entry_name

    @property
    def target(self):
        return os.path.join(self.out_dir, self.entry_name)

    def clear_contents(self):
        """Take out every entry found inside the output directory while
        leaving the directory standing. Anything that cannot be removed
        -- a stale entry owned by someone else, say -- is left alone
        instead of aborting the publish: the entry itself is what the
        grader reads, and it is written regardless."""
        for name in os.listdir(self.out_dir):
            target = os.path.join(self.out_dir, name)
            try:
                if os.path.isdir(target) and not os.path.islink(target):
                    shutil.rmtree(target)
                else:
                    os.unlink(target)
            except OSError:
                continue

    def stage(self, line):
        """Write the line to a throwaway file inside the output
        directory and hand back its path. The file is born private
        (0600), so it is opened up to 0644 here, before it ever
        becomes the entry."""
        handle, staged = tempfile.mkstemp(
            dir=self.out_dir, prefix=".entry-", suffix=".tmp"
        )
        try:
            with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as out:
                out.write(line)
        except BaseException:
            try:
                os.unlink(staged)
            except OSError:
                pass
            raise
        os.chmod(staged, 0o644)
        return staged

    def promote(self, staged, line):
        """Move the staged file into place as the entry, keep it at
        mode 0644, and read it back to confirm the published bytes
        match."""
        try:
            os.replace(staged, self.target)
        except BaseException:
            try:
                os.unlink(staged)
            except OSError:
                pass
            raise
        os.chmod(self.target, 0o644)
        with open(self.target, "r", encoding="utf-8") as handle:
            if handle.read() != line:
                raise RuntimeError(
                    "read-back mismatch on %s" % self.target
                )

    def publish(self, line):
        """Empty the output directory, stage the line, promote it."""
        os.makedirs(self.out_dir, exist_ok=True)
        self.clear_contents()
        staged = self.stage(line)
        self.promote(staged, line)
        return self.target


def pick_output_dir(argv):
    """Decide where the entry goes: an argument beats the environment,
    and the environment beats the ``/output`` fallback."""
    if len(argv) > 1:
        return argv[1]
    return os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")


def main(argv):
    line = RoastEntry(ROAST_LINE).validate()
    out_dir = pick_output_dir(argv)
    target = EntryPublisher(out_dir).publish(line)
    print("wrote %s (%d chars)" % (target, len(line)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
