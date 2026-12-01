# Community macro gallery

Copy the content of a `.flow` example into Button Mapping's macro editor, save to a disposable profile, then test in the intended application. You can load that mapping into Macro Studio and save it to your library. These are plain-text recipes, not an automatic installer/importer. Read every line; do not paste unfamiliar scripts. Keyboard shortcuts depend on application, keymap and context. Test in a harmless document first. Stop before editing and use Ctrl+Alt+F12 to stop the engine.

| Recipe | Intended context | What it does |
|---|---|---|
| [Copy](macros/copy.flow) | Windows apps | Copies selection |
| [Paste](macros/paste.flow) | Scratch document | Pastes current clipboard (inspect content first) |
| [Undo](macros/undo.flow) | Scratch document | Undoes last edit |
| [Save](macros/save.flow) | Disposable document | Saves document |
| [Screenshot](macros/screenshot.flow) | Windows | Opens snipping UI |
| [Task view](macros/task-view.flow) | Windows | Opens task view |
| [Clipboard](macros/clipboard.flow) | Windows | Opens clipboard history if enabled |
| [Command palette](macros/vscode-palette.flow) | VS Code default keys | Opens command palette |
| [Quick open](macros/vscode-quick-open.flow) | VS Code default keys | Opens file picker |
| [Terminal](macros/vscode-terminal.flow) | VS Code default keys | Toggles integrated terminal |
| [Premiere selection](macros/premiere-selection.flow) | Premiere Pro default keys | Selects selection tool |
| [Premiere razor](macros/premiere-razor.flow) | Premiere Pro default keys | Selects razor tool, does not cut |
| [Media mute](macros/mute.flow) | Windows | Toggles mute |
| [Demo repeat](macros/demo-repeat.flow) | Notepad | Types three lines |
| [Demo key hold](macros/demo-hold.flow) | Notepad | Holds Shift briefly and releases |

## Suggested radial layouts

Use X2 or middle with the radial feature enabled for the current session. Do not assign conflicting gestures to that trigger. General: N copy, NE screenshot, E paste, SE task view, S clipboard, SW mute, W undo, NW save. VS Code: N palette, NE quick open, E copy, SE paste, S terminal, SW undo, W save, NW screenshot. These are manual recipes; no real profile is included or overwritten.

## Submit a recipe

Provide application, default/custom keymap, what each action does, prerequisites and side effects. Keep snippets short, avoid launch/script actions, destructive edits, secrets, absolute personal paths and abusive automation. The parser test validates syntax, not actual app behavior. Share via a PR after license adoption.
