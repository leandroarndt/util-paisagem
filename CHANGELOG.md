# Útil paisagem changelog

## 0.8.0

- Optionally protect tiles from automatic deletion (feature request by [Oswald on FlightGear forum](https://forum.flightgear.org/viewtopic.php?p=442031#p442031)).
- Zoom on selected tile is now optional (defaults to zoom).
- Optionally keep centering on aircraft when following it (defaults to keep centering).
- Downloaded tiles may be filled.
- Remember last flight plan directory.
- "Tile", "region" and "route" menus.
- Tile information window.
- Paste comma-separated coordinates ("lat,lon" or "geo:lat,lon").
- License and contributors list at "help" menu.
- Change default telnet port to 5999 in order to avoid conflicts.
- If single tile download is commanded, but the same tile is already queued (same index and resolution), it is not added again (feature request by [Container32](https://github.com/leandroarndt/util-paisagem/issues/22)).
- Numerous changes to tile management and download codes.
- New file and directory verifications should avoid conflicts on previously populated Orthophotos folders (bug report by Emmanuel).
- Automatic storage limit enforcement is now off by default.
- Minimum Python version is now 3.15.

### 0.8.1

- Try to deal with character decoding error and show error if failed (bug reported by [Oswald on FlightGear forum](https://forum.flightgear.org/viewtopic.php?p=442682#p442682) and confirmed by I-PIC68).

## 0.7.0

- Load FlightGear XML route files.
- Make download of ocean tiles optional (they're not really covered by the image service
providers).
- Optionally force download of single tiles despite being oceanic or already downloaded (defaults to force downloads).
- Added scroll bar to waypoints list
- Translations (currently Portuguese, French and Spanish) also available on Windows systems.
- Solved issue #3 (localization on Windows systems).
- Corrected color of tiles downloaded with error on live map update

### 0.7.1

- Configurable connection timeout with FlightGear.
- Next attempt to get aircraft position after a failure is made at the same interval as
if it was successfull.
- New translations are downloaded automatically or from the "File" menu (defaults to automatic translations download).

## 0.6.0

- Additional image provider (USGS).
- Always displays used disk space at the main window.
- Delete region command at "File" menu.
- Use scenery folder on the settings window instead of "Orthophotos".
- Shows FlightGear launch parameters at the settings window.
- Airport search is performed at FlightGear's `apt.dat.gz` first, and only then
at Open Street Map.
- Aircraft position retrieval is now non-blocking.

**Note:** previous "Orthophotos folder" settings are displayed as the
correspondent scenery folder. This change affects only the user interface
and no further action is required from the user.

### 0.6.1

- Fixed search when the input did not correspond to an ICAO code at
FlightGear's `apt.dat.gz`.
- Added information on where the search result was found, helping to distinguish
between an ICAO code recognized by FlightGear or a newer code from Open
Street Maps.
- Opens image service license link on mouse click.

### 0.6.2

- Fixed map visualization issue. (Reported by [Miguel on FlightGear forum](https://forum.flightgear.org/viewtopic.php?p=441772#p441772))

### 0.6.3

- French translation by Emmanuel from FlightGear Forum.

## 0.5.0

- Renews tiles (new image download) after configurable amount of time.
- Provides tile visualizaton, including their state: good, downloaded after error management,
or needing renewal.
- Limits disk usage based on user preferences.
- Automatically searches for upgrades at startup.

### 0.5.1

- Fixed new version message when using the latest available one.

### 0.5.2

- Fixed issue with incomplete rendering of the settings window on Windows.
(Reported by [Patricio on FlightGear forum](https://forum.flightgear.org/viewtopic.php?f=5&t=44533&p=440977#p440970))
- Fixed issue with tiles not updating live on Windows.
(Reported by [Patricio on FlightGear forum](https://forum.flightgear.org/viewtopic.php?f=5&t=44533&p=440977#p440970))
- Fixed issue with disk space limit enforcement possibly deleting everything.

## 0.4.0

- Added image file format to the settings.
- Added threading to tile download and the corresponding setting
to the GUI.
- Empties waypoint name on deletion.
- Moved download resolution to the "download" tab in settings.
- Fixed issue #6 about Windows installations (with embedable Python)
not showing the tile image (it now opens the parent folder).
- Doesn't try to download latitudes greater than 85 degrees (ArcGIS
does not provide them — issue #5).

### 0.4.1

- Fixed an issue which could make download threads run for a long
time in background after closing the app in some situations.
- Application icon

### 0.4.2

- Fixed issue with wrong path being renamed at the settings window.
[Reported and corrected by Zakharov at the FlightGear
Forum.](https://forum.flightgear.org/viewtopic.php?f=5&t=44533&p=440908#p440904)

### 0.4.3

- Corrects tile width calculations on some parts of the southern
hemisphere.

## 0.3.0

- Windows installer
- Rename waypoints
- Added context menus on map:
  - Select tile.
  - Add waypoint.
- Left click on markers centers the map and selects their tiles.
- Added "file" menu:
  - Show orthophotos folder
  - Show tile image
  - Delete tile
- Added "edit" menu:
  - Copy coordinates
  - Copy tile index
  - Settings
- Search with "return" at the search bar and add waypoint on search with "ctrl+return"
- Created a workaround for the bug [reported by Patricio on FlightGear forum](https://forum.flightgear.org/viewtopic.php?f=5&t=44533&p=440849#p440835)
which consisted of babel.numbers.format_decimal throwing babel.core.UnknownLocaleError on windows with locale "spanish_CHILE" (issue #3).
- Corrected images being pushed south on the northern hemisphere ([reported by lomar and Zakharov at the FlightGear forum](https://forum.flightgear.org/viewtopic.php?f=5&t=44533))

## 0.2.0

- Connection settings (FlightGear telnet host, port, following interval).
- Tabbed settings window.
- Settings window shows error dialogs when trying to apply invalid integer entries.
- Telnet connection timeout reduced from 2 seconds to 1 second.
- Added "Found a bug?" menu item.
- "Latest release" menu item now opens latest production release only.

## 0.1.0

- Initial release.