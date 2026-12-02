# microSD restoration research summary

The P905i's stock menu can export an existing i-appli to microSD and restore it to handset storage. The handset creates an encrypted SB1 package and binding metadata; a verified restore launched successfully. The project did not find a supported way to create such a package for an independently authored app. Card identifiers, files, directory listings, capture data and hashes are withheld as owner data. See `firmware-analysis/SD_RESTORE_RESEARCH.md` for the general format research, with personal identifiers sanitized.
