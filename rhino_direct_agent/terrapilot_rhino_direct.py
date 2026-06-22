"""TerraPilot Rhino 8 direct-editing command entry point.

Load this file as a Rhino Python plug-in/script project to expose the named
commands. Running it as a normal Rhino Python script opens a small command
dispatcher as a convenient fallback.
"""

from __future__ import annotations

import os
import sys


SCRIPT_DIRECTORY = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIRECTORY not in sys.path:
    sys.path.insert(0, SCRIPT_DIRECTORY)

try:
    import Rhino
except ImportError:
    Rhino = None

import terrapilot_commands as commands


def TerraPilotStart():
    return commands.start()


def TerraPilotPrompt():
    return commands.prompt()


def TerraPilotSyncPoints():
    return commands.sync_points()


def TerraPilotReset():
    return commands.reset()


def TerraPilotShowState():
    return commands.show_state()


if Rhino is not None:
    class _TerraPilotCommand(Rhino.Commands.Command):
        callback = None

        def RunCommand(self, doc, mode):
            try:
                succeeded = bool(self.callback())
                return (
                    Rhino.Commands.Result.Success
                    if succeeded
                    else Rhino.Commands.Result.Cancel
                )
            except Exception as error:
                Rhino.RhinoApp.WriteLine(
                    "{0} failed: {1}".format(self.EnglishName, error)
                )
                return Rhino.Commands.Result.Failure


    class TerraPilotStartCommand(_TerraPilotCommand):
        @property
        def EnglishName(self):
            return "TerraPilotStart"

        callback = staticmethod(TerraPilotStart)


    class TerraPilotPromptCommand(_TerraPilotCommand):
        @property
        def EnglishName(self):
            return "TerraPilotPrompt"

        callback = staticmethod(TerraPilotPrompt)


    class TerraPilotSyncPointsCommand(_TerraPilotCommand):
        @property
        def EnglishName(self):
            return "TerraPilotSyncPoints"

        callback = staticmethod(TerraPilotSyncPoints)


    class TerraPilotResetCommand(_TerraPilotCommand):
        @property
        def EnglishName(self):
            return "TerraPilotReset"

        callback = staticmethod(TerraPilotReset)


    class TerraPilotShowStateCommand(_TerraPilotCommand):
        @property
        def EnglishName(self):
            return "TerraPilotShowState"

        callback = staticmethod(TerraPilotShowState)


def run_dispatcher():
    if Rhino is None:
        raise RuntimeError("Run this entry point inside Rhino 8.")
    options = [
        "Start",
        "Prompt",
        "SyncPoints",
        "Reset",
        "ShowState",
    ]
    getter = Rhino.Input.Custom.GetOption()
    getter.SetCommandPrompt("TerraPilot action")
    for option in options:
        getter.AddOption(option)
    get_result = getter.Get()
    if get_result != Rhino.Input.GetResult.Option:
        return False
    selected = getter.Option().EnglishName
    callbacks = {
        "Start": TerraPilotStart,
        "Prompt": TerraPilotPrompt,
        "SyncPoints": TerraPilotSyncPoints,
        "Reset": TerraPilotReset,
        "ShowState": TerraPilotShowState,
    }
    return callbacks[selected]()


if __name__ == "__main__":
    run_dispatcher()
