from typing import List, Dict, Set, Union
import os, configparser, math
import tkinter as tk
from queue import Queue
from math import ceil
from decimal import Decimal
from pathlib import Path
from threading import Thread
from datetime import datetime
from tkintermapview.canvas_polygon import CanvasPolygon
from babel.numbers import format_decimal
from utilpaisagem.gui.map_widget import MapWidget
from utilpaisagem.gui.common import format_status, TileColors, LOCALE
from utilpaisagem.gui.settings import Settings
from utilpaisagem.scenery.common import Coordinates
from warnings import warn

lazy from utilpaisagem.scenery.tile import Tile

if 'DEBUG' in os.environ:
    print('*** TILE MANAGER DEBUG MODE ***')
    from pympler.asizeof import asized
    from datetime import datetime
    DEBUG = True
else:
    DEBUG = False

def validate_dir_name(entry:Path) -> bool:
    if entry.is_dir():
        if len(entry.name) != 7:
            return False
        if entry.name[0] != 'w' and entry.name[0] != 'e':
            return False
        if entry.name[4] != 'n' and entry.name[4] != 's':
            return False
        if entry.name[1:3].isdigit() and entry.name[5:6]:
            return True
    return False

def validate_file_name(entry:Path) -> bool:
    if entry.is_file():
        if entry.stem.isdigit() and entry.suffix.lower() in ('.dds', '.png'):
            return True
    return False

def dir_has_contents(dir:Path):
    for item in os.scandir(dir):
        return True
    return False

class TileAge(object):
    index:int
    age:float

    def __init__(self, index:int, timestamp:float):
        self.index, self.age = index, datetime.now() - datetime.fromtimestamp(timestamp)

    def __eq__(self, other):
        if isinstance(other, TileAge):
            return self.index == other.index
        elif isinstance(other, int):
            return self.index == other
        raise ValueError(f'Cannot compare TileAge with object of type {type(other)}')
    
    def __lt__(self, other):
        return self.age < other.age
    
    def __le__(self, other):
        return self.age <= other.age
    
    def __gt__(self, other):
        return self.age > other.age
    
    def __ge__(self, other):
        return self.age >= other.age

class AgeList(list):
    def put(self, item:TileAge):
        if item in self:
            self.pop(self.index(item))
        for i in range(len(self)):
            if item > self[i]:
                self.insert(i, item)
                return
        self.append(item)

class QueuedTile(object):
    """Tile added to TileManager's tile_queue.

    Arguments:
        tile(Tile): Tile instance added to the queue.
        delete(bool=False): if the tile is being deleted or not.
        size(int=0): size of a deleted tile (if tile is not being deleted,
                     size is calculated using Tile.get_size()).
    """
    tile:Tile
    delete:bool
    size:int

    def __init__(self, tile:Tile, delete=False, size:int=0):
        self.tile = tile
        self.delete = delete
        if delete:
            if not size:
                raise ValueError('Tile deletion must provide positive size')
            self.size = size
        else:
            self.size = tile.get_size()

class ManagedTile(object):
    coordinates:Coordinates
    settings:Settings
    path:Path
    index:int
    state:str
    polygon:CanvasPolygon
    intermap:MapWidget
    upstream_queue:Queue
    size_queue:Queue

    count = 0

    def __init__(
        self,
        coordinates:Coordinates,
        index:int,
        state:str,
        map_widget:MapWidget,
        upstream_queue,
        size_queue:Queue
    ):
        self.settings = Settings()
        self.coordinates, self.index, self.state, self.map_widget, self.upstream_queue, self.size_queue = \
            coordinates, index, state, map_widget, upstream_queue, size_queue
        self.polygon = None

        if DEBUG:
            ManagedTile.count += 1

    def draw(self, polygon:CanvasPolygon=None):
        if self.polygon is None or self.polygon.deleted:
            try:
                self.polygon = self.map_widget.set_polygon(
                    [
                        (self.coordinates.lat_top, self.coordinates.lon_left),
                        (self.coordinates.lat_top, self.coordinates.lon_right),
                        (self.coordinates.lat_bottom, self.coordinates.lon_right),
                        (self.coordinates.lat_bottom, self.coordinates.lon_left)
                    ],
                    outline_color=self.state,
                    # fill_color=None,
                    fill_color=self.state if self.settings.fill_tiles else '',
                    border_width=2,
                )
                self.polygon.update(stipple='gray12')
            except ValueError:
                pass # tkintermapview/utility_functions.py", line 12:
                     # ytile = (1.0 - math.log(math.tan(lat_rad) + (1 / math.cos(lat_rad))) / math.pi) / 2.0 * n
                     # ValueError: [math.log] expected a positive input, got 0.0
        else:
            self.map_widget.canvas.itemconfigure(self.polygon.canvas_polygon, state=tk.NORMAL)

    def hide(self):
        if self.polygon is not None:
            # self.map_widget.canvas.itemconfigure(self.polygon.canvas_polygon, state=tk.HIDDEN)
            self.polygon.delete()
            self.polygon = None

class DegreeTile(ManagedTile):
    tiles:Dict
    path:Path

    @staticmethod
    def coordinates_to_index(coordinates:Coordinates) -> int:
        """
        Returns a unique index from coordinates, corresponding to
        the second part of the tile path.

        Arguments:
            coordinates(Coordinates)
        """
        if coordinates.lat_median > 0:
            lat_dir = 'n'
        else:
            lat_dir = 's'
        if coordinates.lon_median > 0:
            lon_dir = 'e'
        else:
            lon_dir = 'w'
        return f'{lon_dir}{abs(math.floor(coordinates.lon_left)):03}' + \
            f'{lat_dir}{abs(math.floor(coordinates.lat_bottom)):02}'
    
    @staticmethod
    def index_to_coordinates(index:str) -> Coordinates:
        if 'w' in index:
            x_sign = -1
        else:
            x_sign = 1
        index = index.strip('we')
        if 'n' in index:
            y_sign = 1
            left, bottom = index.split('n')
        else:
            y_sign = -1
            left, bottom = index.split('s')
        return Coordinates(
            lat1=y_sign * int(bottom) + 1,
            lon1=x_sign * int(left) + 1,
            lat2=y_sign * int(bottom),
            lon2=x_sign * int(left),
        )

    def __init__(self, coordinates:Coordinates, map_widget:MapWidget, path:Path, *args, **kwargs):
        super().__init__(
            coordinates=coordinates,
            index=self.coordinates_to_index(coordinates),
            state=TileColors.degree_tile,
            map_widget=map_widget, *args, **kwargs
        )
        self.path = path
        self.tiles = {}

    def find_tiles(self):
        for item in self.path.iterdir():
            if validate_file_name(item):
                state = TileColors.failed
                if (item.parent / (item.stem + '.log')).exists():
                    tile = Tile(int(item.stem))
                    if tile.is_protected():
                        if tile.is_failed(): state = TileColors.protected_failed
                        elif tile.is_old(): state = TileColors.protected_old
                        else: state = TileColors.protected_good
                    else:
                        if tile.is_failed(): state = TileColors.failed
                        elif tile.is_old(): state = TileColors.old
                        else: state = TileColors.good
                    self.tiles[tile.index] = ManagedTile(
                        coordinates=tile.coordinates,
                        index=tile.index,
                        state=state,
                        map_widget=self.map_widget,
                        upstream_queue=self.upstream_queue,
                        size_queue=self.size_queue,
                    )
                elif item.suffix.lower() == '.png' or item.suffix.lower() == '.dds':
                    self.tiles[int(item.stem)] = ManagedTile(
                        coordinates=Tile.index_to_coordinates(int(item.stem)),
                        index=int(item.stem),
                        state=TileColors.failed,
                        map_widget=self.map_widget,
                        upstream_queue=self.upstream_queue,
                        size_queue=self.size_queue,
                    )
                try:
                    self.size_queue.put_nowait((TileAge(int(item.stem), os.path.getmtime(item.with_suffix('.log'))), os.path.getsize(item), state))
                except FileNotFoundError:
                    self.size_queue.put_nowait((TileAge(int(item.stem), 0), os.path.getsize(item), state))

class GreatTile(ManagedTile):
    tiles:List[DegreeTile]

    def __init__(self, coordinates:Coordinates, map_widget:MapWidget, *args, **kwargs):
        super().__init__(
            coordinates=coordinates,
            index=self.coordinates_to_index(coordinates),
            state=TileColors.great_tile,
            map_widget=map_widget, *args, **kwargs
        )
        self.tiles = {}
        self.path = self.get_path(self.coordinates)
    
    @staticmethod
    def get_path(coordinates:Coordinates) -> Path:
        return Path(Settings().orthophotos_folder) / \
            (f'{'w' if coordinates.lon_left < 0 else 'e'}{abs(coordinates.lon_left):03}' + \
            f'{'s' if coordinates.lat_bottom < 0 else 'n'}{abs(coordinates.lat_bottom):-02}')

    @staticmethod
    def coordinates_to_index(coordinates:Coordinates) -> int:
        """
        Returns a unique index from coordinates, corresponding to
        the first part of the tile path.

        Arguments:
            coordinates(Coordinates)
        """
        if coordinates.lat_median > 0:
            lat_dir = 'n'
        else:
            lat_dir = 's'
        if coordinates.lon_median > 0:
            lon_dir = 'e'
        else:
            lon_dir = 'w'
        return f'{lon_dir}{abs(math.floor(coordinates.lon_left/10)) * 10:03}' + \
            f'{lat_dir}{abs(math.floor(coordinates.lat_bottom / 10) * 10):02}'
    
    @staticmethod
    def index_to_coordinates(index:str) -> Coordinates:
        if 'w' in index:
            x_sign = -1
        else:
            x_sign = 1
        index = index.strip('we')
        if 'n' in index:
            y_sign = 1
            left, bottom = index.split('n')
        else:
            y_sign = -1
            left, bottom = index.split('s')
        return Coordinates(
            lat1=y_sign * int(bottom) + 10,
            lon1=x_sign * int(left) + 10,
            lat2=y_sign * int(bottom),
            lon2=x_sign * int(left),
        )

    def find_degree_tiles(self):
        self.tiles = {}
        for item in self.path.iterdir():
            if item.is_dir() and validate_dir_name(item):
                if dir_has_contents(item):
                    lat_bottom = -int(item.name[5:]) if item.name[4] == 's' else int(item.name[5:])
                    lon_left = -int(item.name[1:4]) if item.name[0] == 'w' else int(item.name[1:4])
                    dt = DegreeTile(
                        coordinates=Coordinates(
                            lat1=lat_bottom,
                            lon1=lon_left,
                            lat2=lat_bottom+1,
                            lon2=lon_left+1
                        ),
                        map_widget=self.map_widget,
                        path=item,
                        upstream_queue=self.upstream_queue,
                        size_queue=self.size_queue,
                    )
                    self.tiles[dt.index] = dt
                    dt.find_tiles()
                    try:
                        self.upstream_queue.put_nowait(
                            format_status(
                                _('Finished scanning folder "{folder}".').format(folder=item),
                                self,
                            )
                        )
                        self.map_widget.master.update()
                        self.map_widget.master.update_idletasks()
                    except RuntimeError as e: # Happens if app closed before finishing
                        return
                else:
                    os.rmdir(item) # Removes empty folder


class TileManager(object):
    settings:Settings

    great_tiles:Dict
    active_tiles:List
    detail_level:int
    map_tiles:List
    disk_usage:int
    tile_list:AgeList
    search_complete:bool
    deleting_tiles:bool
    
    upstream_queue:Queue
    map_widget:MapWidget
    tile_queue:Queue
    size_queue:Queue
    protected_queue:Queue
    protected_size:int
    protected_tiles:Set[int]
    alert_protected:bool

    def __init__(self, upstream_queue:Queue, map_widget:MapWidget):
        from utilpaisagem.scenery.tile import Tile

        self.settings = Settings()
        self.tile_queue = Queue()
        self.size_queue = Queue()
        self.protected_queue = Queue()
        self.upstream_queue, self.map_widget = upstream_queue, map_widget
        self.active_tiles = []
        self.great_tiles = {}
        self.map_tiles = {}
        self.map_widget.after(200, self.update)
        self.disk_usage = 0
        self.tile_list = AgeList()
        self.search_complete = False
        self.deleting_tiles = False
        self.protected_size = 0
        self.protected_tiles = set()
        self.alert_protected = True

        self.map_widget.after(200, self.read_size_queue)
        self.map_widget.after(200, self.read_protected_queue)

    def read_size_queue(self):
        while not self.size_queue.empty():
            item = self.size_queue.get_nowait()
            if isinstance(item[0], TileAge):
                self.tile_list.put(item[0])
            else:
                try:
                    self.tile_list.pop(self.tile_list.index(item[0]))
                except ValueError:
                    pass # already poped from tile_list
            self.disk_usage += item[1]
            if len(item)> 2:
                if item[2] in (TileColors.protected_good, TileColors.protected_failed, TileColors.protected_failed):
                    self.protected_size += item[1]
                    self.protected_tiles.add(item[0].index)

        if self.settings.auto_clean:
            self.enforce_storage_limits()

        self.map_widget.after(200, self.read_size_queue)
    
    def read_protected_queue(self):
        while not self.protected_queue.empty():
            item:Tile = self.protected_queue.get_nowait()
            if item.is_protected():
                if item.index not in self.protected_tiles:
                    self.protected_size += item.get_size()
                self.protected_tiles.add(item.index)
            else:
                try:
                    self.protected_tiles.remove(item.index)
                    self.protected_size -= item.get_size()
                except:
                    pass
        
        self.map_widget.after(200, self.read_protected_queue)

    def enforce_storage_limits(self):
        if not self.settings.auto_clean and self.disk_usage < self.settings.max_disk_usage:
            self.upstream_queue.put_nowait(format_status(
                _('Current disk usage ({space} MB) does not exceed limit ({limit} MB).').format(
                    space=format_decimal(
                        Decimal(self.disk_usage / 1024 ** 2).quantize(Decimal('1.00')),
                        locale=LOCALE,
                    ),
                    limit=format_decimal(
                        Decimal(self.settings.max_disk_usage / 1024 ** 2).quantize(Decimal('1.00')),
                        locale=LOCALE,
                    ),
                ),
                self,
            ))
            self.alert_protected = True
            return
        elif self.disk_usage > self.settings.max_disk_usage and \
            self.disk_usage <= self.protected_size:
            if self.alert_protected or not self.settings.auto_clean:
                if self.disk_usage > 0:
                    self.upstream_queue.put_nowait(format_status(
                        _('Cannot reduce disk usage: all remaining tiles have been preserved from automatic deletion.'),
                        self,
                    ))
                    self.alert_protected = False
            return
        if self.search_complete:
            if self.disk_usage > self.settings.max_disk_usage:
                self.deleting_tiles = True
                self.alert_protected = True
                self.upstream_queue.put_nowait(format_status(
                    _('Disk space usage ({space} MB) exceeds limit ({limit} MB). Deleting unused tiles.').format(
                        space=format_decimal(
                            Decimal(self.disk_usage / 1024 ** 2).quantize(Decimal('1.00')),
                            locale=LOCALE,
                        ),
                        limit=format_decimal(
                            Decimal(self.settings.max_disk_usage / 1024 ** 2).quantize(Decimal('1.00')),
                            locale=LOCALE,
                        ),
                    ),
                    self,
                ))
                delete_list = self.tile_list.copy()
                # while self.disk_usage > self.settings.max_disk_usage:# and self.tile_list:
                while delete_list:
                    if self.disk_usage <= self.settings.max_disk_usage:
                        break
                    t = Tile(delete_list.pop(0).index, tile_manager=self)
                    if not t.is_protected():
                        path = t.get_path()
                        self.disk_usage -= t.get_size()
                        t.delete_files(auto_clean=True) # It already communicates with TileManager.tile_queue
                self.upstream_queue.put_nowait(format_status(
                    _('Finished deleting unused tiles. Current disk usage: {space} MB.').format(
                        space=format_decimal(
                            Decimal(self.disk_usage / 1024 ** 2).quantize(Decimal('1.00')),
                            locale=LOCALE,
                        ),
                    ),
                    self,
                ))
            self.alert_protected = True
            self.deleting_tiles = False

    def find_great_tiles(self):
        def find_degrees():
            nonlocal all_gts
            while all_gts:
                gt = all_gts.pop(0)
                gt.find_degree_tiles()
        
        if self.deleting_tiles:
            return # Tasks may not be concomitant

        # Halts disk space management
        self.search_complete = False

        # Inform user
        self.upstream_queue.put_nowait(format_status(_('Searching for tiles to display'), self))

        # Reset tile management
        gt_keys = list(self.great_tiles.keys())
        for gt_key in gt_keys:
            gt = self.great_tiles.pop(gt_key)
            dt_keys = list(gt.tiles.keys())
            for dt_key in dt_keys:
                dt = gt.tiles.pop(dt_key)
                tile_keys = list(dt.tiles.keys())
                for tile_key in tile_keys:
                    tile = dt.tiles.pop(tile_key)
                    tile.hide()
                dt.hide()
            gt.hide()
        self.disk_usage = 0
        self.protected_size = 0
        self.protected_tiles = set()

        # Scan orthophotos folder
        if DEBUG:
            start = datetime.now()
            print(f'Starting benchmark at {start}...', flush=True)
        self.great_tiles = {}
        if Path(self.settings.orthophotos_folder).is_dir():
            for item in Path(self.settings.orthophotos_folder).iterdir():
                if validate_dir_name(item):
                    if dir_has_contents(item):
                        for subitem in item.iterdir():
                            if validate_dir_name(subitem) and not dir_has_contents(subitem):
                                os.rmdir(subitem)
                        if dir_has_contents(item):
                            lat_bottom = -int(item.name[5:]) if item.name[4] == 's' else int(item.name[5:])
                            lon_left = -int(item.name[1:4]) if item.name[0] == 'w' else int(item.name[1:4])
                            gt = GreatTile(
                                coordinates=Coordinates(
                                    lat1=lat_bottom,
                                    lon1=lon_left,
                                    lat2=lat_bottom+10,
                                    lon2=lon_left+10
                                ),
                                map_widget=self.map_widget,
                                upstream_queue=self.upstream_queue,
                                size_queue=self.size_queue,
                            )
                            self.great_tiles[gt.index] = gt
                        else:
                            os.rmdir(item)
                    else:
                        os.rmdir(item) # Removes empty folder

        try:
            self.map_widget.master.update()
            self.map_widget.master.update_idletasks()
        except RuntimeError as e: # Happens if app closed before finishing
            return

        all_gts = list(self.great_tiles.values())
        # Should terminate when main thread quits
        threads = [Thread(target=find_degrees, daemon=True) for x in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.map_widget.updated = True

        self.upstream_queue.put_nowait(
            format_status(_('Finished searching for tiles to display.'), self)
            )
        self.search_complete = True

        if DEBUG:
            print(f'Time spent processing tiles: {datetime.now() - start}')
            print(f'Total: {ManagedTile.count} tiles.')
            print(f'Disk usage: {self.disk_usage} bytes.')
            print(f'Memory used to manage {ManagedTile.count} tiles: {asized(self)}')
            for gt in self.great_tiles.values():
                for dt in gt.tiles.values():
                    for tile in dt.tiles.values():
                        print(f'Memory used by a single tile: {asized(tile)}')
                        break
                    break
                break
    
    def update(self):
        tile:QueuedTile
        
        updated_tiles = []

        while not self.tile_queue.empty():
            updated_tiles.append(self.tile_queue.get_nowait())
        for tile in updated_tiles:
            if not isinstance(tile, QueuedTile):
                warn(
                    'Putting lists on Tilemanager.tile_queue is deprecated. Use QueuedTile instead.',
                    DeprecationWarning,
                    stacklevel=2
                )
                print(
                    '***DEPRECATION:***',
                    'Putting lists on Tilemanager.tile_queue is deprecated. Use QueuedTile instead.'
                )
                gt_index, dt_index = tile[-1]
                if tile[0] < 0: # Delete tile by index
                    try:
                        if tile[2]:
                            self.size_queue.put_nowait((abs(tile[0]), -tile[2]))
                    except IndexError:
                        pass # self.read_size_queue() poped it already
                    try:
                        t = self.great_tiles[gt_index].tiles[dt_index].tiles.pop(abs(tile[0]))
                        if t.state in (TileColors.protected_good, TileColors.protected_failed, TileColors.protected_old):
                            self.protected_size -= tile[2]
                    except KeyError:
                        self.upstream_queue.put_nowait(format_status(
                            _('Could not delete tile {index}: not found.').format(
                                index=abs(tile[0]),
                            ),
                            self,
                        ))
                        continue
                    try: t.polygon.delete()
                    except AttributeError: pass
                    if gt_index in self.great_tiles:
                        if dt_index in self.great_tiles[gt_index].tiles:
                            if not self.great_tiles[gt_index].tiles[dt_index].tiles:
                                t = self.great_tiles[gt_index].tiles.pop(dt_index)
                                t.hide()
                        if not self.great_tiles[gt_index].tiles:
                            t = self.great_tiles.pop(gt_index)
                            t.hide()
                    self.upstream_queue.put_nowait(format_status(
                        _('Tile {index} deleted.').format(index=abs(tile[0])),
                        self,
                    )) # This is the end of the deletion process.
                else:
                    if tile[3] in (TileColors.protected_good, TileColors.protected_failed, TileColors.protected_old):
                        self.protected_size += os.path.getsize(tile[2])
                    try:
                        t = self.great_tiles[gt_index].tiles[dt_index].tiles[tile[0]]
                    except KeyError:
                        self.size_queue.put_nowait((TileAge(tile[0], os.path.getmtime(tile[2].with_suffix('.log'))), os.path.getsize(tile[2])))
                        t = ManagedTile(
                            coordinates=tile[1],
                            index=tile[0],
                            state=tile[3],
                            map_widget=self.map_widget,
                            upstream_queue=self.upstream_queue,
                            size_queue=self.size_queue,
                        )
                        if gt_index not in self.great_tiles:
                            gt = GreatTile(
                                coordinates=GreatTile.index_to_coordinates(gt_index),
                                map_widget=self.map_widget,
                                upstream_queue=self.upstream_queue,
                                size_queue=self.size_queue,
                            )
                            self.great_tiles[gt_index] = gt
                        if dt_index not in self.great_tiles[gt_index].tiles:
                            dt = DegreeTile(
                                coordinates=DegreeTile.index_to_coordinates(dt_index),
                                map_widget=self.map_widget,
                                path=tile[2].parent,
                                upstream_queue=self.upstream_queue,
                                size_queue=self.size_queue,
                            )
                            self.great_tiles[gt_index].tiles[dt_index] = dt
                    if tile[0] not in self.great_tiles[gt_index].tiles[dt_index].tiles:
                        self.great_tiles[gt_index].tiles[dt_index].tiles[tile[0]] = t
                    if self.great_tiles[gt_index].polygon is None and \
                        self.detail_level == self.settings.detail_zero:
                        self.great_tiles[gt_index].draw()
                    elif self.great_tiles[gt_index].tiles[dt_index].polygon is None and \
                        self.detail_level == self.settings.detail_degree:
                        self.great_tiles[gt_index].tiles[dt_index].draw()
                    elif self.great_tiles[gt_index].tiles[dt_index].tiles[tile[0]].polygon is None and \
                        self.detail_level == self.settings.detail_tile:
                        self.great_tiles[gt_index].tiles[dt_index].tiles[tile[0]].draw()
                    elif self.detail_level == self.settings.detail_tile:
                        self.great_tiles[gt_index].tiles[dt_index].tiles[tile[0]].state = tile[3]
                        self.great_tiles[gt_index].tiles[dt_index].tiles[tile[0]].polygon.update(
                            outline_color=tile[3]
                        )
            else:
                dt_index = tile.tile.get_path().name
                gt_index = tile.tile.get_path().parent.name
                if tile.delete:
                    self.size_queue.put_nowait((tile.tile.index, -tile.size))
                    if tile.tile.is_protected():
                        try:
                            self.protected_tiles.remove(tile.tile.index)
                            self.protected_size -= tile.size
                        except KeyError:
                            pass
                    try:
                        mt = self.great_tiles[gt_index].tiles[dt_index].tiles.pop(tile.tile.index)
                    except KeyError:
                        self.upstream_queue.put_nowait(format_status(
                            _('Could not delete tile {index}: not found.').format(
                                index=abs(tile[0]),
                            ),
                            self,
                        ))
                        continue
                    try:
                        mt.polygon.delete()
                    except AttributeError:
                        pass
                    if gt_index in self.great_tiles:
                        if dt_index in self.great_tiles[gt_index].tiles:
                            if not self.great_tiles[gt_index].tiles[dt_index].tiles:
                                dt = self.great_tiles[gt_index].tiles.pop(dt_index)
                                dt.hide()
                        if not self.great_tiles[gt_index].tiles:
                            gt = self.great_tiles.pop(gt_index)
                            gt.hide()
                    self.upstream_queue.put_nowait(format_status(
                        _('Tile {index} deleted.').format(index=tile.tile.index),
                        self,
                    )) # This is the end of the deletion process.
                else:
                    self.protected_queue.put_nowait(tile.tile)
                    state = TileColors.failed
                    if tile.tile.is_protected():
                        if tile.tile.is_failed():
                            state = TileColors.protected_failed
                        elif tile.tile.is_old():
                            state = TileColors.protected_old
                        else:
                            state = TileColors.protected_good
                    else:
                        if tile.tile.is_failed():
                            state = TileColors.failed
                        elif tile.tile.is_old():
                            state = TileColors.old
                        else:
                            state = TileColors.good
                    try:
                        t = self.great_tiles[gt_index].tiles[dt_index].tiles[tile.tile.index]
                    except KeyError:
                        self.size_queue.put_nowait(
                            (
                                TileAge(
                                    tile.tile.index,
                                    os.path.getmtime(tile.tile.get_path() / f'{tile.tile.index}.log'),
                                ),
                                tile.size,
                            ),
                        )
                        t = ManagedTile(
                            coordinates=tile.tile.coordinates,
                            index=tile.tile.index,
                            state=state,
                            map_widget=self.map_widget,
                            upstream_queue=self.upstream_queue,
                            size_queue=self.size_queue,
                        )
                        if gt_index not in self.great_tiles:
                            gt = GreatTile(
                                coordinates=GreatTile.index_to_coordinates(gt_index),
                                map_widget=self.map_widget,
                                upstream_queue=self.upstream_queue,
                                size_queue=self.size_queue,
                            )
                            self.great_tiles[gt_index] = gt
                        if dt_index not in self.great_tiles[gt_index].tiles:
                            dt = DegreeTile(
                                coordinates=DegreeTile.index_to_coordinates(dt_index),
                                map_widget=self.map_widget,
                                path=tile.tile.get_path(),
                                upstream_queue=self.upstream_queue,
                                size_queue=self.size_queue,
                            )
                            self.great_tiles[gt_index].tiles[dt_index] = dt
                    if tile.tile.index not in self.great_tiles[gt_index].tiles[dt_index].tiles:
                        self.great_tiles[gt_index].tiles[dt_index].tiles[tile.tile.index] = t
                    if self.great_tiles[gt_index].polygon is None and \
                        self.detail_level == self.settings.detail_zero:
                        self.great_tiles[gt_index].draw()
                    elif self.great_tiles[gt_index].tiles[dt_index].polygon is None and \
                        self.detail_level == self.settings.detail_degree:
                        self.great_tiles[gt_index].tiles[dt_index].draw()
                    elif self.great_tiles[gt_index].tiles[dt_index].tiles[tile.tile.index].polygon is None and \
                        self.detail_level == self.settings.detail_tile:
                        self.great_tiles[gt_index].tiles[dt_index].tiles[tile.tile.index].draw()
                    elif self.detail_level == self.settings.detail_tile:
                        self.great_tiles[gt_index].tiles[dt_index].tiles[tile.tile.index].state = state
                        self.great_tiles[gt_index].tiles[dt_index].tiles[tile.tile.index].polygon.update(
                            outline_color=state
                        )
        if updated_tiles or self.map_widget.updated:
            try:
                self.update_active_tiles()
            except OverflowError:
                pass # Needs to wait until ready
            except ValueError:
                pass # Randomly throws "ValueError: math domain error"
                    # at tkintermapview\utility_functions.py", line 12

        self.map_widget.after(200, self.update)

    def update_active_tiles(self):
        canvas_limits = self.map_widget.get_canvas_coords()
        if canvas_limits.lat_top - canvas_limits.lat_bottom > self.settings.detail_degree or \
            canvas_limits.lon_right - canvas_limits.lon_left > self.settings.detail_degree:
            self.detail_level = self.settings.detail_zero
        elif canvas_limits.lat_top - canvas_limits.lat_bottom > self.settings.detail_tile or \
            canvas_limits.lon_right - canvas_limits.lon_left > self.settings.detail_tile:
            self.detail_level = self.settings.detail_degree
        else:
            self.detail_level = self.settings.detail_tile

        current_active_tiles = []
        for tile in self.great_tiles.values():
            if tile.coordinates.lat_top > canvas_limits.lat_bottom and \
                tile.coordinates.lat_bottom < canvas_limits.lat_top and \
                tile.coordinates.lon_left < canvas_limits.lon_right and \
                tile.coordinates.lon_right > canvas_limits.lon_left:
                if self.detail_level == self.settings.detail_zero:
                    current_active_tiles.append(tile)
                else:
                    if not tile.tiles:
                        tile.find_degree_tiles()
                    for dt in tile.tiles.values():
                        if dt.coordinates.lat_top > canvas_limits.lat_bottom - self.settings.detail_degree / 4 and \
                            dt.coordinates.lat_bottom < canvas_limits.lat_top + self.settings.detail_degree / 4 and \
                            dt.coordinates.lon_left < canvas_limits.lon_right + self.settings.detail_degree / 4 and \
                            dt.coordinates.lon_right > canvas_limits.lon_left - self.settings.detail_degree / 4:
                            if self.detail_level == self.settings.detail_degree:
                                current_active_tiles.append(dt)
                            else:
                                if not dt.tiles:
                                    dt.find_tiles()
                                for t in dt.tiles.values():
                                    if t.coordinates.lat_top > canvas_limits.lat_bottom - self.settings.detail_tile / 8 and \
                                        t.coordinates.lat_bottom < canvas_limits.lat_top + self.settings.detail_tile / 8 and \
                                        t.coordinates.lon_left < canvas_limits.lon_right + self.settings.detail_tile / 8 and \
                                        t.coordinates.lon_right > canvas_limits.lon_left - self.settings.detail_tile / 8:
                                        current_active_tiles.append(t)
                                    else:
                                        t.hide()
                        else:
                            dt.hide()

            else:
                tile.hide()

        for tile in current_active_tiles:
            if tile not in self.active_tiles:
                tile.draw()
        for tile in self.active_tiles:
            if tile not in current_active_tiles:
                tile.hide()
        
        self.active_tiles = current_active_tiles

    def tiles_update_fill(self):
        for tile in self.active_tiles:
            tile.polygon.update(fill_color=tile.state if self.settings.fill_tiles else '')
