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


## Logging

During a run of nobnop a logfile should be produced.

1. Filename of the logfile has the format "YYYY-MM-DD-nobnop.log"
2. Location of the logfile is the source's basefolder.

## UI

Should display two tables / filetrees.
On the left the source and on the right the target.


