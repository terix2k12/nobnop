# Requirements

The tool is a python application to manage backups.
Under the hood it should not reinvent the wheel, but use rsync.

## Installation/Execution

Use a dedicated virtual environment and `uv` package manager.

## Functional requirements

The files from several computers (source) should be copied to a backup location (target).

Very important: No files should be deleted!

- not every source holds the complete target file tree, only "slices" are copied to target.
- the target can be replicated onto different backup locations.
- Duplicate image/audio and video files should be detected. For example with a hash function.
- Renamed files should be reported to the user
- A configuration file should be passed to the app as json file via CLI.
- The configuration file must hold following information:
    - Basepath of the source
    - A target path of each folder
- The configuration file can hold following information:
    - A collection of folders to be rsynced to target
    - A collection of files to be rsynced to target

## Logging

During a run of nobnop a logfile should be produced.

1. Filename of the logfile has the format "YYYY-MM-DD-nobnop.log"
2. Location of the logfile is the source's basefolder.

## UI

Should display two tables / filetrees.
On the left the source and on the right the target.


