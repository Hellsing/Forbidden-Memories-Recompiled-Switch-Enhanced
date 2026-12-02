#!/usr/bin/env python3
"""The checkpoints of a player's replay in play (notes/replays.md, "Jumping in a replay"; src/pc/debug/replay_seek.c):
CTest's, as CI has no disc. Skipped (77) without the game (YFM_EXECUTABLE, else tmp/pc/game32/memories-pc[.exe]) or the
disc (MEMORIES_DISC). Headless, on the virtual clock, with SDL's dummy sound, through MEMORIES_PLAY.

What this holds, and no seek is in it (the seek is a later change):

  1. The control: a play with MEMORIES_REPLAY_CHECKPOINT_EVERY=60 ends `all as recorded` and takes checkpoints, on
     - a replay recorded from boot that reaches the first duel (a checkpoint is taken in the duel's mode),
     - a replay recorded from here (F8, the control channel's `record`) with a save at the shop,
     - one replay recorded from boot per code mod of tests/pc/replays/mod-*, with that fixture's mods and options on.
       The fixtures themselves are not played: they were recorded from a script (`C 1 1 jump duel ...`), and a player's
       replay never holds a C line (it is refused), so each mod's set is recorded again from boot with the pads of the
       first duel played on to a battle (gameplay_inputs.animated_battle_inputs: a spell, the CPU's summon and attack,
       a summon and an attack of the player's, about 20,000 frames): the serializer holds the SPU and tells the mod its
       SAVE event at every checkpoint, which is what the control is for, and the mod is on for the whole play, with
       checkpoints taken in the duel.
     The same file with no variable, and with EVERY=0, takes none and ends as recorded too.
  2. What a checkpoint does and does not wait for: from boot the first is taken after the logos and the movie (mode byte
     not 0), they are VBlanks apart as asked, and never in the opening movie.
  3. The control channel's `checkpoints` says how many are kept, the bytes of their pages, and the newest one's frame.
  4. A recording plain (a recording.txt, no .yfmreplay) takes none, whatever the variable says.
  5. The budget: MEMORIES_REPLAY_CHECKPOINT_MB=16 over the longest file thins the older half, keeps the first checkpoint
     and the newest, holds the bytes to the budget, and the play is still `all as recorded`.

The text of the game's log is read as UTF-8, and no path is matched by a pattern: the work folder may hold spaces and
letters that are not ASCII (win_unicode_ctest.py)."""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import player_replay_test as player  # noqa: E402  (its helpers: recording, running and checking replays)
import yfm_control  # noqa: E402  (player put tools/pc on the path)
from gameplay_inputs import animated_battle_inputs  # noqa: E402

ROOT, EXE, SKIP = player.ROOT, player.EXE, player.SKIP
FIXTURES = ROOT / "tests/pc/replays"
SUMMARY = re.compile(r"replay: checkpoints: (\d+) kept of (\d+) taken \((\d+) thinned, (\d+) left out\), the first at VBlank (\d+) "
                     r"and the newest at VBlank (\d+), ([0-9.]+) MiB unique of (\d+) MiB, every (\d+) VBlanks; on the game's thread "
                     r"([0-9.]+) ms median, ([0-9.]+) ms longest")
TAKEN = re.compile(r"replay checkpoint (\d+): VBlank (\d+) frame (\d+) mode ([0-9a-f]{2}),")
CHECKED = player.CHECKED
DUEL = 3
BATTLE_FRAMES = 20500   # animated_battle_inputs' last press is at frame 20,006


class Play:
    """What a play of a file told: the summary line, the checkpoints it traced, the check's end."""

    def __init__(self, text: str, every: int | None):
        self.text = text
        self.every = every
        self.played = None   # the recording the play wrote (MEMORIES_RECORD), with the mod lines it played with
        found = SUMMARY.findall(text)
        assert len(found) <= 1, f"the summary was told {len(found)} times"
        self.summary = found[0] if found else None
        self.points = [(int(n), int(v), int(f), int(m, 16)) for n, v, f, m in TAKEN.findall(text)]
        done = CHECKED.search(text)
        self.done = done.group(2) if done else None
        self.frames = int(done.group(1)) if done else 0

    @property
    def kept(self) -> int:
        return int(self.summary[0]) if self.summary else 0

    @property
    def taken(self) -> int:
        return int(self.summary[1]) if self.summary else 0

    @property
    def thinned(self) -> int:
        return int(self.summary[2]) if self.summary else 0

    @property
    def left_out(self) -> int:
        return int(self.summary[3]) if self.summary else 0

    @property
    def first(self) -> int:
        return int(self.summary[4])

    @property
    def newest(self) -> int:
        return int(self.summary[5])

    @property
    def unique(self) -> float:
        return float(self.summary[6])

    @property
    def budget(self) -> int:
        return int(self.summary[7])

    @property
    def median_ms(self) -> float:
        return float(self.summary[9])

    @property
    def longest_ms(self) -> float:
        return float(self.summary[10])


def play(work: Path, tag: str, file: Path, every: int | None, mb: int | None = None) -> Play:
    """The file played through MEMORIES_PLAY by a viewer with every shipped code mod off, with the checkpoint variables
    (EVERY unset when None), traced; its frames compared with the recording's by replay.py as well as by the game."""
    played = work / f"{tag}-played.txt"
    extra = {"MEMORIES_PLAY": str(file), "MEMORIES_RECORD": str(played), "MEMORIES_TRACE": "state"}
    if every is not None:
        extra["MEMORIES_REPLAY_CHECKPOINT_EVERY"] = str(every)
    if mb is not None:
        extra["MEMORIES_REPLAY_CHECKPOINT_MB"] = str(mb)
    text = player.run_game(player.environment(work / f"{tag}-user", player.settings_for(), **extra), work / f"{tag}.log")
    result = Play(text, every)
    result.played = played
    assert result.done == "all as recorded", f"{tag}: the play is not as recorded ({result.done}); see {work / f'{tag}.log'}"
    player.checked(file, played, tag)
    return result


def takes_none(result: Play, tag: str) -> None:
    assert result.summary is None and not result.points, f"{tag}: a play with checkpoints off took some: {result.points[:2]}"
    assert "replay checkpoint" not in result.text and "checkpoints:" not in result.text, f"{tag}: the log speaks of checkpoints"


def takes_some(result: Play, tag: str, every: int, from_boot: bool) -> None:
    assert result.summary, f"{tag}: no checkpoint was taken (the summary line is missing)"
    assert result.kept > 0 and result.taken >= result.kept and result.left_out == 0, result.summary
    assert int(result.summary[8]) == every, result.summary
    assert result.budget in (64, 128, 256), result.summary   # 32-bit desktop, Android, 64-bit desktop
    assert len(result.points) == result.taken, f"{tag}: {len(result.points)} traced, {result.taken} taken"
    vblanks = [vblank for _, vblank, _, _ in result.points]
    assert vblanks == sorted(set(vblanks)), "the checkpoints are not in order"
    assert all(later - earlier >= every for earlier, later in zip(vblanks, vblanks[1:])), \
        f"{tag}: two checkpoints less than {every} VBlanks apart: {vblanks[:8]}"
    # Every checkpoint of a play from boot is after the logos and the movie: the mode byte is not 0 (and the opening's
    # frames, 316 to 600, are not among them).
    if from_boot:
        assert all(mode for _, _, _, mode in result.points), f"{tag}: a checkpoint was taken with the mode byte 0"
        assert result.points[0][2] > 600, f"{tag}: the first checkpoint is at frame {result.points[0][2]}, in the opening"
    assert result.first == vblanks[0], f"{tag}: the first checkpoint was dropped or never kept: {result.summary}"
    assert result.newest == vblanks[-1], f"{tag}: the newest checkpoint is not the last taken: {result.summary}"
    assert result.unique <= result.budget, result.summary
    print(f"replay_seek_test: {tag}: {result.frames} frames as recorded, {result.kept} checkpoints "
          f"({result.unique:.1f} MiB unique of {result.budget}), the first at frame {result.points[0][2]}, "
          f"{result.median_ms:.2f} ms median and {result.longest_ms:.2f} ms longest on the game's thread")


def gate(work: Path, label: str, file: Path, from_boot: bool) -> Play:
    """D7's control: the same file with EVERY=60, with none asked for, and with EVERY=0."""
    on = play(work, f"{label}-60", file, 60)
    takes_some(on, f"{label}, EVERY=60", 60, from_boot)
    takes_none(play(work, f"{label}-unset", file, None), f"{label}, EVERY unset")
    takes_none(play(work, f"{label}-0", file, 0), f"{label}, EVERY=0")
    return on


def mod_settings(fixture: Path) -> dict[str, int]:
    header = json.loads((fixture / "replay.json").read_text(encoding="utf-8"))["header"]
    return {key: int(value) for key, value in header["settings"].items() if key.startswith("mod.")}


def the_control_channel(work: Path, file: Path) -> None:
    """`checkpoints` while the play runs: none before the first point is taken, then a count, the bytes and the newest
    frame that grow with the play; and with EVERY=0 it says none, and `info` still ends as it did."""
    for every, wanted in ((60, True), (0, False)):
        tag = f"channel-{every}"
        game = yfm_control.Game(EXE, out=work / tag, env={"MEMORIES_PLAY": str(file), "MEMORIES_USER_DIR": str(work / f"{tag}-user"),
                                                          "MEMORIES_REPLAY_CHECKPOINT_EVERY": str(every), "SDL_AUDIODRIVER": "dummy",
                                                          "MEMORIES_REPLAY_CHECKPOINT_MB": ""},   # the default, not one inherited
                                settings={"mod.3d-monsters": 0, "mod.hand-camera": 0})
        try:
            before = game.checkpoints()   # at the start, before the recorder has read its variables or any point has passed
            assert before["checkpoints"] == 0 and before["unique"] == 0 and "newest" not in before, before
            game.wait_until(lambda g: g.info()["frame"] >= 1500, 3000, every=100, what="frame 1500")
            reached = game.info()["frame"]
            first = game.checkpoints()
            assert first["every"] == every, first
            if wanted:
                assert first["checkpoints"] > 0 and first["unique"] > 4 << 20 and 600 < first["newest"] <= reached, first
                assert first["vblank"] >= first["newest"] - 1, first
                game.step(300)
                later = game.checkpoints()
                assert later["checkpoints"] > first["checkpoints"] and later["newest"] > first["newest"], (first, later)
                assert later["unique"] >= first["unique"], (first, later)
            else:
                assert first == {"checkpoints": 0, "unique": 0, "every": 0}, first
            assert game.command("info").endswith(" replay playing"), game.command("info")
            try:
                game.command("checkpoints 1")
                raise AssertionError("an argument to checkpoints was taken")
            except yfm_control.ControlError as refused:
                assert "usage: checkpoints" in str(refused), refused
        finally:
            game.close()
    print("replay_seek_test: the control channel's checkpoints: none before the first, counted after, none when off")


def a_plain_play_takes_none(work: Path, file: Path) -> None:
    """A recording.txt (MEMORIES_PLAY of a plain recording, not a .yfmreplay) is the agents' play: no checkpoint."""
    with zipfile.ZipFile(file) as archive:
        plain = work / "plain-recording.txt"
        plain.write_bytes(archive.read("recording.txt"))
    played = work / "plain-played.txt"
    text = player.run_game(player.environment(work / "plain-user", MEMORIES_PLAY=str(plain), MEMORIES_RECORD=str(played),
                                              MEMORIES_REPLAY_CHECKPOINT_EVERY="60", MEMORIES_TRACE="state"), work / "plain.log")
    takes_none(Play(text, 60), "a plain play")
    assert "the recording ends at VBlank" in text
    print("replay_seek_test: a plain recording takes no checkpoint")


def the_deck_slot_list(work: Path) -> None:
    """A checkpoint at every point (EVERY=1) of a replay whose `A ... deck-slots` line opens the list: none is taken at the
    line's point, where the list is asked for and not open yet (DeckMenu_Pending: a state does not keep the request), nor
    while it is up, and the play is as recorded. player_replay_test makes the file (and checks it without checkpoints)."""
    player.deck_slots_are_in_the_replay(work)
    file = work / "decks.yfmreplay"
    actions = [line for line in player.whole_replay(file) if line.startswith("A ")]
    assert len(actions) == 1, actions
    asked = int(actions[0].split()[2])
    result = play(work, "decks-1", file, 1)
    frames = [frame for _, _, frame, _ in result.points]
    assert frames and asked not in frames, f"a checkpoint was taken at the deck slot list's request, frame {asked}"
    before = [frame for frame in frames if frame < asked]
    after = [frame for frame in frames if frame > asked]
    assert before and after, f"no checkpoint around frame {asked}: {frames[:4]} ... {frames[-4:]}"
    # Every point but the list's takes one: the gap is the request and the list (answered with five presses, 30 frames apart).
    assert after[0] - asked > 60, f"checkpoints were taken while the list was up: {before[-3:]} {after[:3]}"
    assert asked - before[-1] <= 10 and all(b - a <= 10 for a, b in zip(before, before[1:])), \
        f"points before the list were skipped: {before[-8:]}, the request at {asked}"
    assert result.left_out == 0, result.summary
    print(f"replay_seek_test: at every point, none from the deck slot list's request (frame {asked}) to frame {after[0]}, "
          f"{result.taken} taken, as recorded")


def the_budget(work: Path, file: Path, unlimited: Play) -> None:
    """MEMORIES_REPLAY_CHECKPOINT_MB=16: the first and the newest stay, the bytes hold, the play is as recorded. When
    16 MiB are never reached (the pages are 97 to 99 % shared) a tighter budget says the same, and the test says so."""
    mb = 16
    result = play(work, "budget-16", file, 60, mb)
    if not result.thinned:
        print(f"replay_seek_test: {mb} MiB was never reached ({unlimited.unique:.1f} MiB unique over {unlimited.taken} checkpoints): "
              "a tighter budget")
        mb = max(1, int(unlimited.unique) // 2)
        result = play(work, f"budget-{mb}", file, 60, mb)
    assert result.thinned > 0, f"nothing was thinned at {mb} MiB: {result.summary}"
    assert result.budget == mb and result.kept == result.taken - result.thinned and result.kept >= 2, result.summary
    assert result.first == result.points[0][1] and result.newest == result.points[-1][1], \
        f"the first or the newest checkpoint was thinned: {result.summary}, first {result.points[0]}, last {result.points[-1]}"
    assert result.unique <= mb or result.kept == 2, result.summary
    assert result.left_out == 0, result.summary
    print(f"replay_seek_test: at {mb} MiB {result.thinned} of {result.taken} checkpoints were thinned, {result.kept} kept "
          f"({result.unique:.1f} MiB unique), the first and the newest among them")
    # An impossible budget: under one image. The first and the newest are all that stay.
    result = play(work, "budget-1", file, 60, 1)
    assert result.kept == 2 and result.first == result.points[0][1] and result.newest == result.points[-1][1], result.summary
    print("replay_seek_test: at 1 MiB (under one state) the first and the newest are the two that stay")


def main() -> int:
    if not EXE.is_file() or not player.DISC or not Path(player.DISC).is_file():
        print("replay_seek_test: skipped (needs the game and MEMORIES_DISC)")
        return SKIP
    work = Path(tempfile.mkdtemp(prefix="replay-seek-", dir=os.environ.get("PLAYER_REPLAY_TMP")))
    try:
        # From boot, to the first duel.
        boot = player.record_from_boot_item(work, "ck-boot", dict(player.SHIPPED_OFF), presses=player.names_presses(),
                                            frames=player.NAMES_FRAMES)
        on = gate(work, "from boot", boot, True)
        assert any(mode & 0x1F == DUEL for _, _, _, mode in on.points), f"no checkpoint was taken in a duel: {on.points[-3:]}"
        the_control_channel(work, boot)
        a_plain_play_takes_none(work, boot)
        # From here (F8), through a save at the shop.
        here = player.record_at_run_time(work)
        longest = gate(work, "from here", here, False)
        the_budget(work, here, longest)
        the_deck_slot_list(work)
        # Each code mod's own set, recorded from boot (see the module's note: the fixtures hold C lines).
        for fixture in sorted(FIXTURES.glob("mod-*")):
            assert (fixture / "recording.txt").read_text(encoding="utf-8").count("\nC ") >= 1, \
                f"{fixture.name} no longer has a C line: play the fixture itself, packed with replay.py's packer"
            settings = {**player.SHIPPED_OFF, **mod_settings(fixture)}
            file = player.record_from_boot_item(work, f"ck-{fixture.name}", settings, presses=animated_battle_inputs(),
                                                frames=BATTLE_FRAMES)
            wanted = sorted(json.loads((fixture / "replay.json").read_text(encoding="utf-8"))["header"]["mods"])
            recorded = sorted(player.facts(player.recording_lines(file), "mods").get("mods", "").split())
            assert recorded == wanted, f"{fixture.name}: the replay was recorded with the mods {recorded}, the fixture's are {wanted}"
            on = gate(work, fixture.name, file, True)
            in_duel = sum(1 for _, _, _, mode in on.points if mode & 0x1F == DUEL)
            assert in_duel >= 100 and on.frames > BATTLE_FRAMES - 600, \
                f"{fixture.name}: {in_duel} checkpoints in the duel over {on.frames} frames: the play did not reach the battle"
            # The mods were on in the play too, with the fixture's options (the replay turns them on for the viewer).
            played = player.facts(on.played, "mods", "mod-settings")
            assert sorted(played["mods"].split()) == wanted, f"{fixture.name}: the play ran with {played['mods']}, not {wanted}"
            options = {key: value for key, value in mod_settings(fixture).items() if key.count(".") > 1}
            for key, value in options.items():
                assert f"{key}={value}" in played.get("mod-settings", "").split(), f"{fixture.name}: {key} did not reach the play: {played}"
    except BaseException:
        print(f"replay_seek_test: kept {work}")
        raise
    shutil.rmtree(work, ignore_errors=True)
    print("replay_seek_test: passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
