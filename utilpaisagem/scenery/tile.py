from typing import Union
from numbers import Number
from pathlib import Path
from urllib.error import URLError, ContentTooShortError
from queue import Queue
from PIL import Image
from threading import Thread
from decimal import Decimal
from datetime import datetime, timedelta
import math, tempfile, shutil, os, ast
from configparser import ConfigParser
from babel.numbers import format_decimal
from utilpaisagem.scenery.common import Coordinates, DOWNLOAD_RES, MIN_RES, MAX_RES
from utilpaisagem.scenery.image_service import ImageService
from utilpaisagem.gui.common import format_status, TileColors, QUIT, LOCALE
from utilpaisagem.gui.settings import Settings
lazy from utilpaisagem.gui.tile_manager import TileManager, QueuedTile


class NeedsRenewalError(Exception):
    pass

class ForcedDownloadError(Exception):
    pass

class Tile(object):
    """
    Scenery tiles with the corresponding index and coordinates.
    """
    # Index, coordinates and width based on
    # https://web.archive.org/web/20170526193251/http://fgphotoscenery.square7.ch/#howto
    
    index:int
    coordinates:Coordinates
    resolution:int
    upstream_queue:Union[Queue|None]
    # tile_manager_queue:Union[Queue|None]
    tile_manager:Union[TileManager|None]
    settings:Settings
    single:bool
    base_path:Path
    log_path:Path
    log:ConfigParser

    def __init__(
        self,
        index:int=0,
        lat:Number=float('nan'),
        lon:Number=float('nan'), 
        resolution:int=DOWNLOAD_RES,
        upstream_queue:Union[Queue|None]=None,
        tile_manager:Union[TileManager|None]=None,
        single=False,
    ):
        """
        New Tile object defined by either index or by coordinates.
        """
        self.upstream_queue = upstream_queue
        self.tile_manager = tile_manager

        if not index and (math.isnan(lat) or math.isnan(lon)):
            raise ValueError('Invalid parameters. Should be given either index or lat and lon.')
        if index:
            self.index = index
        else:
            self.index = Tile.coordinates_to_index(lat, lon)
        self.coordinates = Tile.index_to_coordinates(self.index)
        self.proportion = (self.coordinates.lon_right - self.coordinates.lon_left) / 0.125 # Width / height
        if  MIN_RES <= resolution <= MAX_RES:
            self.resolution = resolution
        else:
            raise ValueError(f'Invalid resolution. Should be at least {MIN_RES} and at most {MAX_RES}.')
        
        self.settings = Settings()
        self.single = single
        self.base_path = self.settings.orthophotos_folder
        self.log = ConfigParser(defaults={
            'resolution': 0,
            'format': '',
            'success': False,
            'lines': 1,
            'columns': 1,
            'failures': [],
            'protected': False,
        })
        self.log.add_section('INFO')
        self.log_path = self.get_path() / f'{self.index}.log'
        self.log.read(self.log_path)

    def __repr__(self):
        return f'<{self.__class__.__name__}(lat={self.coordinates.lat_median}, lon={self.coordinates.lon_median})>'
    
    def __hash__(self):
        return self.index * 100 + self.resolution
    
    def __eq__(self, other):
        if isinstance(other, self.__class__):
            return self.index == other.index and self.resolution == other.resolution
        return False

    def _divide(self, image_service:ImageService, download_res:int) -> list:
        """
        Subdivide a tile for download based on image_service's maximum resolution
        and default download resolution. Each resulting cell will have at most
        default resolution height and image services's maximum resolution width.

        Arguments:
            image_service(ImageService): an object with max_size as resolution limit
            download_res: the exponent of two of the resolution (e.g. 1024 = 2**10;
                download_res will be 10)

        Returns:
            list: a list of lists of Coordinate objects in an xy grid
                ((coord1x1, coord1x2 ...), (coord2x1, coord2x2 ...), ...)
        """
        if download_res > self.resolution: download_res = self.resolution
        vertical = 2 ** (self.resolution - download_res)
        full_width = self.proportion * 2**self.resolution # Full image width
        if full_width / vertical > image_service.max_size:
            horizontal = int(full_width // image_service.max_size)
        else:
            horizontal = vertical
        if self.upstream_queue is None:
            print(f'Dividing tile in {vertical} lines and {horizontal} columns.')
        else:
            self.upstream_queue.put_nowait(format_status(
                    _('Dividing tile {index} in {vertical} lines and {horizontal} columns.').format(
                    index=self.index,
                    vertical=vertical,
                    horizontal=horizontal
                ), self)
            )
        height = 0.125 / vertical
        width = (self.coordinates.lon_right - self.coordinates.lon_left) / horizontal
        return [[Coordinates (
            lat1=self.coordinates.lat_top - y*height,
            lon1=self.coordinates.lon_left + x*width,
            lat2=self.coordinates.lat_top - (y+1)*height,
            lon2=self.coordinates.lon_left + (x+1)*width
            ) for x in range(horizontal)] for y in range(vertical)]

    def _glue(self, path:Path, base_name:str, lines:int, columns:int, size:[tuple,list], compress='smart') -> Path:
        """
        Join images into a single file. Returns path to file.
        
        Args:
            path(Path): path to the orthophotos folder, including it.
            base_name(str): base of the file name.
            lines(int): number of image lines.
            columns: number of image columns.
            size: image size (integer width x height)
        """
        cell_size = (int(size[0]/columns), int(size[1]/lines))
        result:Image = Image.new('RGB', size)
        for line in range(lines):
            for column in range(columns):
                with Image.open(path / f'{base_name}-{line}-{column}.png') as image:
                    if image.size != cell_size:
                        image = image.resize(cell_size)
                    result.paste(image, (cell_size[0]*column, cell_size[1]*line))
        if compress == 'smart' or compress == 'png':
            filename = path / f'{base_name}.png'
            result.save(path / f'{base_name}.png', optimize = True)
            if compress == 'smart' and os.path.getsize(filename) > result.size[0] * result.size[1] * 3 / 6: # DXT1 has a 6:1 compression ratio
                compress = 'dds'
                if self.upstream_queue is None:
                    print('DDS is smaller than optimized PNG.')
                else:
                    self.upstream_queue.put_nowait(format_status(
                        _('Tile {index}: DDS is smaller than optimized PNG.').format(index=self.index),
                        self
                    ))
            elif compress == 'smart':
                if self.upstream_queue is None:
                    print('Optimized PNG is smaller than DDS.')
                else:
                    self.upstream_queue.put_nowait(format_status(
                        _('Tile {index}: optimized PNG is smaller than DDS.').format(index=self.index),
                        self
                    ))
        if compress == 'dds':
            filename = path / f'{base_name}.dds'
            result.save(filename, pixel_format='DXT1')
        return Path(filename)

    def get_path(self) -> Path:
        """Returns the path to the tile file.
        """
        if self.coordinates.lat_median > 0:
            lat_dir = 'n'
        else:
            lat_dir = 's'
        if self.coordinates.lon_median > 0:
            lon_dir = 'e'
        else:
            lon_dir = 'w'
        return self.base_path / Path(f'{lon_dir}{abs(math.floor(self.coordinates.lon_left/10)) * 10:03}' + \
            f'{lat_dir}{abs(math.floor(self.coordinates.lat_bottom / 10) * 10):02}') / \
            Path(f'{lon_dir}{abs(math.floor(self.coordinates.lon_left)):03}' + \
            f'{lat_dir}{abs(math.floor(self.coordinates.lat_bottom)):02}')

    def has_log(self) -> bool:
        """Returns True if there is a log file for the tile."""
        return (self.get_path() / f'{self.index}.log').exists()

    def is_failed(self) -> bool:
        """Returns download status of a tile."""
        if self.log['INFO']['success'] != 'True' or ast.literal_eval(self.log['INFO']['failures']) != []:
            return True
        return False

    def is_old(self):
        """Returns True if the tile download is older than Settings.renewal_age."""
        if datetime.now() - datetime.fromtimestamp(os.path.getmtime(self.log_path)) > \
            timedelta(days=self.settings.renewal_age):
            return True
        return False

    def is_protected(self):
        """Returns True if tile is set protected (not to be deleted by age or storage limit)."""
        return self.log['INFO']['protected'] == 'True'
    
    def protect(self):
        """Sets tile as protected (not to be deleted by age or storage limit)."""
        if not self.log_path.exists():
            if self.upstream_queue is None:
                print(f'Tile {self.index}\'s log file not found.')
            else:
                self.upstream_queue.put_nowait(format_status(
                    _('Tile {index}\'s log file not found.').format(index=self.index),
                    self,
                ))
            return
        self.log['INFO']['protected'] = 'True'
        with open(self.log_path, 'w') as logfile:
            self.log.write(logfile)
        self.tile_manager.protected_queue.put_nowait(self)
        self.tile_manager.tile_queue.put_nowait(QueuedTile(self))
        if self.upstream_queue is None:
            print(f'Tile {self.index} protected from automatic deletion.')
        else:
            self.upstream_queue.put_nowait(format_status(
                _('Tile {index} protected from automatic deletion.').format(index=self.index),
                self,
            ))

    def unprotect(self):
        """Sets tile as not protected (can be deleted by age or storage limit)."""
        if not self.log_path.exists():
            if self.upstream_queue is None:
                print(f'Tile {self.index}\'s log file not found.')
            else:
                self.upstream_queue.put_nowait(format_status(
                    _('Tile {index}\'s log file not found.').format(index=self.index),
                    self,
                ))
            return
        self.log['INFO']['protected'] = 'False'
        with open(self.log_path, 'w') as logfile:
            self.log.write(logfile)
        self.tile_manager.protected_queue.put_nowait(self)
        self.tile_manager.tile_queue.put_nowait(QueuedTile(self))
        if self.upstream_queue is None:
            print(f'Tile {self.index} is not protected from automatic deletion anymore.')
        else:
            self.upstream_queue.put_nowait(format_status(
                _('Tile {index} is not protected from automatic deletion anymore.').format(index=self.index),
                self,
            ))

    def retrieve(
        self,
        image_service:ImageService,
        download_res:int=DOWNLOAD_RES,
        compress:str='smart',
        upstream_queue:Union[Queue|None]=None,
        # tile_manager_queue:Union[Queue|None]=None
    ):
        """
        Tests if the image exists and is not needed to regenerate it. If Ok, touch the
        file in order to know that it has been used. The image should be generated again if it is smaller than the demanded
        resolution or there was an error in the previous processing.
        
        Args:
            image_service(ImagerService): image downloader
            download_res(int): exponent of two representing vertical image size
            compress(str): compression method, either 'png', 'dds' or 'smart'. Defaults to 'smart'
            upstream_queue(Queue): queue for user communication
        """
        if (not image_service.can_download(self.coordinates)) and \
            not (self.single and self.settings.force_single_tile):
            if self.upstream_queue is None:
                print(_(
                    'Area from {lat_top:.03f}, {lon_left:.03f} to {lat_bottom:.03f}, {lon_right:.03f}  is not covered by {service_name}'
                ).format(
                    lat_top=self.coordinates.lat_top,
                    lon_left=self.coordinates.lon_left,
                    lat_bottom=self.coordinates.lat_bottom,
                    lon_right=self.coordinates.lon_right,
                    service_name=image_service.name,
                ))
            else:
                self.upstream_queue.put_nowait(_(
                    'Area from {lat_top}, {lon_left} to {lat_bottom}, {lon_right} is not covered by {service_name}'
                ).format(
                    lat_top=format_decimal(Decimal(self.coordinates.lat_top).quantize(Decimal('0.001')), locale=LOCALE),
                    lon_left=format_decimal(Decimal(self.coordinates.lon_left).quantize(Decimal('0.001')), locale=LOCALE),
                    lat_bottom=format_decimal(Decimal(self.coordinates.lat_bottom).quantize(Decimal('0.001')), locale=LOCALE),
                    lon_right=format_decimal(Decimal(self.coordinates.lon_right).quantize(Decimal('0.001')), locale=LOCALE),
                    service_name=image_service.name,
                ))
            return
        def downloader():
            nonlocal download_queue, self
            while not download_queue.empty():
                if QUIT.is_set():
                    break
                current, line, cell = download_queue.get_nowait()
                do_download(current, line, cell)
                download_queue.task_done()

        def do_download(current, line, cell):
            nonlocal self, total, divisions, errors, failures
            if self.upstream_queue is None:
                text = f'Downloading image {current}/{total}...'
                print(text, end='', flush=True)
            else:
                self.upstream_queue.put_nowait(format_status(
                    _('Downloading image {current}/{total} of tile {index}...').format(
                        current=current,
                        total=total,
                        index=self.index
                    ),
                    self
                ))
            exception, done = image_service.download(
                Path(cache) / f'{self.index}-{line}-{cell}.png',
                divisions[line][cell],
                2**download_res
            )
            current += 1
            if exception is not None:
                errors += 1
                if not done:
                    failures.append((line, cell))
            elif not self.upstream_queue:
                print('\b'*len(text), end='', flush=True)

        path = self.get_path()
        # Ok? Touch it.
        # Else:
            # divide
            # download parts
            # attempt to sanitize download errors (partially TODO)
            # glue
            # compress
        if self.upstream_queue is None:
            print(f'Processing tile {self.index} ({self.coordinates.lat_median}, {self.coordinates.lon_median})...')
        else:
            self.upstream_queue.put_nowait(format_status(
                _('Processing tile {index} ({lat_median}, {lon_median})...').format(
                    index=self.index,
                    lat_median=self.coordinates.lat_median,
                    lon_median=self.coordinates.lon_median,
                ),
                self
            ))

        # Verify if exists, resolution is equal or higher and there were no failures
        if self.has_log():
            delete = False
            try:
                if int(self.log['INFO']['resolution']) < self.resolution:
                    if self.upstream_queue is None:
                        print('Previously downloaded file has smaller resolution. Downloading again.')
                    else:
                        self.upstream_queue.put_nowait(format_status(
                            _('Previously downloaded file has smaller resolution. Downloading again.'),
                            self
                        ))
                    raise AssertionError
                if self.is_failed():
                    if self.upstream_queue is None:
                        print('Failure on previous download. Downloading again.')
                    else:
                        self.upstream_queue.put_nowait(format_status(
                            _('Failure on previous download. Downloading again.'),
                            self
                        ))
                    raise AssertionError
                if compress != 'smart':
                    if self.log['INFO']['format'] != compress or self.log['INFO']['format'] == '':
                        if self.upstream_queue is None:
                            print(f'Tile {self.index} has not been saved as a {compress.upper()} file. Downloading again.')
                        else:
                            self.upstream_queue.put_nowait(format_status(
                                _('Tile {index} has not been saved as a {format} file. Downloading again.').format(
                                    index=self.index,
                                    format=compress.upper(),
                                ),
                                self
                            ))
                        self.log_path.unlink()
                        raise AssertionError
                if compress != 'smart' and \
                not (path / f"{self.index}.{self.log['INFO']['format']}").exists():
                    p = path / f"{self.index}.{self.log['INFO']['format']}"
                    if self.upstream_queue is None:
                        print('Previous download was not found where expected ("{p}"). Downloading again.'.format(p=p))
                    else:
                        self.upstream_queue.put_nowait(format_status(
                            _('Previous download was not found where expected ("{p}"). Downloading again.').format(p=p),
                            self    
                        ))
                    raise AssertionError
                if compress == 'smart' and self.log['INFO']['format'] != '' \
                and not (
                    (path / f"{self.index}.png").exists() or \
                    (path / f"{self.index}.dds").exists()
                ):
                    if self.upstream_queue is None:
                        print('Previous download was not found where expected ("{path}"). Downloading again.'.format(p=p))
                    else:
                        self.upstream_queue.put_nowait(format_status(
                            _('Previous download was not found where expected ("{p}"). Downloading again.').format(p=path),
                            self    
                        ))
                if self.is_old():
                    raise NeedsRenewalError
                if self.single and self.settings.force_single_tile:
                    raise ForcedDownloadError
                if self.upstream_queue is None:
                    print(f'Tile {self.index} has already been downloaded. Skipping.')
                else:
                    self.upstream_queue.put_nowait(format_status(
                        _('Tile {index} has already been downloaded. Skipping.').format(index=self.index),
                        self
                    ))
                Path(path / f"{self.index}.{self.log['INFO']['format']}").touch(exist_ok=True)
                Path(path / f"{self.index}.log").touch(exist_ok=True)
                return # skips processing if everything is fine
            except (AssertionError, ValueError, KeyError, FileNotFoundError) as e:
                if not isinstance(e, AssertionError):
                    if self.upstream_queue is None:
                        print(f'Failed to check previous download ("{e}"). Downloading again.')
                    else:
                        self.upstream_queue.put_nowait(format_status(
                            _('Failed to check previous download ("{e}"). Downloading again.').format(e=e),
                            self
                        ))
                delete = True
            except NeedsRenewalError:
                if self.upstream_queue is None:
                    print(f'Tile {self.index} needs renewal. Downloading again.')
                else:
                    self.upstream_queue.put_nowait(format_status(
                        _('Tile {index} needs renewal. Downloading again.').format(index=self.index),
                        self,
                    ))
                delete = True
            except ForcedDownloadError:
                if self.upstream_queue is None:
                    print(f'Forced download of tile {self.index}.')
                else:
                    self.upstream_queue.put_nowait(format_status(
                        _('Forced download of tile {index}.').format(index=self.index),
                        self,
                    ))
                delete = True
            if delete:
                # Remove previously downloaded file
                if Path(path / f'{self.index}.png').exists():
                    Path(path / f'{self.index}.png').unlink()
                if Path(path / f'{self.index}.dds').exists():
                    Path(path / f'{self.index}.dds').unlink()

        # Download
        divisions = self._divide(image_service, download_res)
        errors = 0
        failures = []
        try:
            with tempfile.TemporaryDirectory(prefix='util-paisagem-') as cache:
                # Download
                total = len(divisions) * len(divisions[0])
                current = 1
                download_queue = Queue()
                for line in range(len(divisions)):
                    for cell in range(len(divisions[line])):
                        download_queue.put_nowait((current, line, cell))
                        current += 1
                threads = []
                for t in range(self.settings.image_threads):
                    threads.append(Thread(target=downloader))
                for t in threads:
                    t.start()
                while threads:
                    threads.pop().join()
                if self.upstream_queue is None:
                    print(f'Downloaded tile {self.index}.     ')
                else:
                    self.upstream_queue.put_nowait(format_status(
                        _('Downloaded tile {index}.').format(index=self.index),
                        self
                    ))

                filename = self._glue(
                    path=Path(cache),
                    base_name=str(self.index),
                    lines=len(divisions),
                    columns=len(divisions[0]),
                    size=(int(2**self.resolution*self.proportion), int(2**self.resolution)),
                    compress=compress
                )

                #Move
                if filename.exists():
                    if not path.is_dir():
                        path.mkdir(parents=True)
                    shutil.copy(filename, path)
                    if self.upstream_queue is None:
                        print(f'Tile {self.index}\'s photographic scenery placed at {path}.')
                    else:
                        self.upstream_queue.put_nowait(format_status(
                            _('Tile {index}\'s photographic scenery placed at {path}.').format(
                                index=self.index,
                                path=path
                            ),
                            self
                        ))
                elif self.upstream_queue is None:
                    print(f'Tile {self.index}\'s photographic scenery could not be saved.')
                else:
                    self.upstream_queue.put_nowait(format_status(
                            _('Tile {self.index}\'s photographic scenery could not be saved.').format(
                                index=self.index,
                            ),
                            self
                        ))

                # Write log
                self.log['INFO'] = {
                    'resolution': self.resolution,
                    'format': filename.suffix[1:],
                    'success': errors == 0,
                    'lines': len(divisions),
                    'columns': len(divisions[0]),
                    'failures': failures,
                }
                with open(self.log_path, 'w') as logfile:
                    self.log.write(logfile)
                    # if self.is_protected():
                    #     state = [TileColors.protected_good if errors == 0 else TileColors.protected_failed]
                    # else:
                    #     state = [TileColors.good if errors == 0 else TileColors.failed]
                # self.tile_manager.tile_queue.put_nowait((
                #     self.index,
                #     self.coordinates,
                #     self.get_path() / filename.name,
                #     state,
                #     str(self.get_path()).split(os.sep)[-2:],
                # ))
                if self.tile_manager is not None:
                    self.tile_manager.tile_queue.put_nowait((QueuedTile(tile=self)))

        except (URLError, ContentTooShortError) as e:
            if QUIT.is_set:
                return
            try:
                # if self.is_protected:
                #     state = TileColors.protected_failed
                # else:
                #     state = TileColors.failed
                # self.tile_manager.tile_queue.put_nowait((
                #     self.index,
                #     self.coordinates,
                #     self.get_path() / filename.name,
                #     state,
                #     str(self.get_path()).split(os.sep)[-2:],
                # ))
                if self.tile_manager is not None:
                    self.tile_manager.tile_queue.put_nowait((QueuedTile(tile=self)))
            except AttributeError:
                pass
            if self.resolution > MIN_RES:
                if self.upstream_queue is None:
                    print(f'Error downloading cell {self.index}[{line}][{cell}]: {e}.')
                else:
                    self.upstream_queue.put_nowait(format_status(
                        _('Error downloading cell {index}[{line}][{cell}]: {e}.').format(
                            index=self.index,
                            line=line,
                            cell=cell,
                            e=e,
                        ),
                        self
                    ))
                #self.resolution -= 1
                #self.retrieve(path, image_service, download_res-1, compress)
            else:
                if self.upstream_queue is None:
                    print(f'Error downloading cell {self.index}[{line}][{cell}]: {e}.')
                else:
                    self.upstream_queue.put_nowait(format_status(
                        _('Error downloading cell {index}[{line}][{cell}]: {e}.').format(
                            index=self.index,
                            line=line,
                            cell=cell,
                            e=e,
                        ),
                        self
                    ))
                # TODO: download wider area and crop; use neighboring image, if any
        except FileNotFoundError as e:
            if QUIT.is_set:
                return
            else:
                if (self.get_path() / (self.index + '.png')).exists() or \
                    (self.get_path() / (self.index + '.dds')).exists():
                    try:
                        # if self.is_protected():
                        #     state = TileColors.protected_failed
                        # else:
                        #     state = TileColors.failed
                        # self.tile_manager.tile_queue.put_nowait((
                        #     self.index,
                        #     self.coordinates,
                        #     self.get_path() / filename.name,
                        #     state,
                        #     str(self.get_path()).split(os.sep)[-2:],
                        # ))
                        if self.tile_manager is not None:
                            self.tile_manager.tile_queue.put_nowait((QueuedTile(tile=self)))
                    except AttributeError:
                        pass
                raise e

    def files_exist(self) -> bool:
        """Returns true if any of .DDS, .PNG or .LOG files exist."""
        dds = self.get_path().glob(f'{self.index}.dds', case_sensitive=False)
        for file in dds:
            return True
        png = self.get_path().glob(f'{self.index}.png', case_sensitive=False)
        for file in png:
            return True
        log = self.get_path().glob(f'{self.index}.log', case_sensitive=False)
        for file in log:
            return True
        return False

    def get_size(self) -> int:
        """Returns the size of the image file."""
        # try:
        #     self.get_path()
        # else:
        if self.log['INFO']['format'] == 'dds':
            return os.path.getsize(self.get_path() / f'{self.index}.dds')
        elif self.log['INFO']['format'] == 'png':
            return os.path.getsize(self.get_path() / f'{self.index}.png')
        dds = self.get_path().glob(f'{self.index}.dds', case_sensitive=False)
        for file in dds:
            return os.path.getsize(file)
        png = self.get_path().glob(f'{self.index}.png', case_sensitive=False)
        for file in png:
            return os.path.getsize(file)

    def delete_files(self, auto_clean=False):
        size = 0
        dds = self.get_path().glob(f'{self.index}.dds', case_sensitive=False)
        for file in dds:
            size += os.path.getsize(file)
            file.unlink()
        png = self.get_path().glob(f'{self.index}.png', case_sensitive=False)
        for file in png:
            size += os.path.getsize(file)
            file.unlink()
        log = self.get_path().glob(f'{self.index}.log', case_sensitive=False)
        for file in log:
            file.unlink()
        if self.tile_manager is not None:
            if auto_clean or size == 0:
                self.tile_manager.tile_queue.put_nowait((-self.index, self.coordinates, 0, str(self.get_path()).split(os.sep)[-2:]))
            else:
                # self.tile_manager.tile_queue.put_nowait((-self.index, self.coordinates, size, str(self.get_path()).split(os.sep)[-2:]))
                self.tile_manager.tile_queue.put_nowait((QueuedTile(tile=self, delete=True, size=size)))

    @classmethod
    def tile_width(cls, lat):
        """
        Tile width in degrees according to the latitude
        (FlightGear uses a variable tile width according to the latitude.
        See https://wiki.flightgear.org/Tile_Index_Scheme).
        """

        width_table=(
            (89, 12),
            (86, 4),
            (83, 2),
            (76, 1),
            (62, 0.5),
            (22, 0.25),
            (-22, 0.125),
            (-62, 0.25),
            (-76, 0.5),
            (-83, 1),
            (-86, 2),
            (-89, 4),
            (-90, 12),
        )
        for i in range(len(width_table)):
            if lat>=width_table[i][0]:
                return width_table[i][1]

    @classmethod
    def index_to_coordinates(cls, tile_index):
        """
        Converts FlightGear scenery indexes into geographical coordinates.

        Args:
            tile_index (int): scenery tile index

        Returns:
            Coordinates instance
        """
        base_x    = (tile_index>>14) - 180
        base_y    = ((tile_index-((base_x+180)<<14)) >>6) - 90
        y         =  (tile_index-(((base_x+180)<<14)+ ((base_y+90) << 6))) >> 3
        x         =  tile_index-(((((base_x+180)<<14)+ ((base_y+90) << 6))) + (y << 3))
        tile_width = cls.tile_width(base_y)
        return Coordinates(
            lat1=(base_y + 0.125 * y),
            lat2=base_y + 0.125 * (y+1),
            lon1=base_x + x * tile_width,
            lon2=base_x + (x+1) * tile_width
        )
    
    @classmethod
    def coordinates_to_index(cls, lat:Number, lon:Number):
        """Converts a coordinate pair into a FlightGear scenery tile index.

        Args:
            lat: latitude
            lon: longitude
        """
        base_y    = math.floor(lat)
        y         = int((lat-base_y)*8)
        tile_width = cls.tile_width(lat)
        base_x    = math.floor(math.floor(lon/tile_width)*tile_width)
        if base_x<-180:
            base_x=-180
        x         = int(math.floor((lon-base_x)/tile_width))
        tile_index = int(((int(math.floor(lon))+180)<<14) + ((int(math.floor(lat))+ 90) << 6) + (y << 3) + x)
        return tile_index
