# Requirements

The tool is a python application to manage backups.

## Technical requirements

- Under the hood it should not reinvent the wheel, but use rsync.
- Use a dedicated virtual environment and `uv` package manager.
- It is fine if it runs on Linux only

## Functional requirements

The files from several computers (source) should be copied to a backup location (target).

Very important: No files should be deleted!

- not every source holds the complete target file tree, only "slices" are copied to target.
- the target can be replicated onto different backup locations.
- Duplicate image/audio and video files should be detected. For example with a hash function.
- Renamed files should be reported to the user
- at startup the tool interactively asks which target is currently connected (e.g.,
  which external drive is plugged in right now) and on what source the tool is running
- A configuration file should be passed to the app as json file via CLI.
- The configuration file must hold following information:
    - Basepath of the source
    - A target path of each folder
- The configuration file can hold following information:
    - A collection of folders to be rsynced to target
    - A collection of files to be rsynced to target
    - the config holds multiple known sources/targets,

When a renamed file is detected (same content hash, different name/path), what should nobnop do beyond reporting it? → Report only, still copy as new

### CLI control

### TUI control

- Main menu:
    If source/target are not specified yet, you should be able to select them here.
    Indicate the selection with a ticked checkbox.
    Continue only when source and target selected.
    Give the option to exit the app with 'q' hotkey.
- File menu:
    Should display two tables / filetrees.
    On the left the source and on the right the target.
    The file trees should be collapsable and expandable.
    File/leaf rows should display the last edited date and the used hash.
    File trees should show all files/folders present in source/target, but if not configured in the config show as "inactive"
    Inactive folders should not be expanded directly to safe time/mem consumption
    

    Give the option to exit the app with 'q' hotkey.
    Give the option to run a dry-run 'r' hotkey.
    Give the option run duplicate detection with 'd' hotkey.
    Give the option to sync only selected 's' hotkey.
    Give the option to sync all with 'a' hotkey.
    Give the option to go back to source/target selection with 'b' hotkey.

### Logging

During a run of nobnop a logfile should be produced.

1. Filename of the logfile has the format "YYYY-MM-DD-hh-mm-ss-nobnop.log"
2. Location of the logfile is the source's basefolder.
