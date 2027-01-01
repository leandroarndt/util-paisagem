from typing import MutableMapping
import numpy, cv2, math, hashlib, requests, tempfile, shutil
from pathlib import Path
from urllib import request
from numbers import Number
from collections import OrderedDict
from threading import Thread
from github3 import GitHub
from github3.exceptions import NotFoundError, ForbiddenError
from urllib.error import URLError, ContentTooShortError
from utilpaisagem.scenery.common import Coordinates, DOWNLOAD_RES, MIN_RES
from utilpaisagem.gui.settings import Settings
from utilpaisagem.app_info import resources_path, world_data_dir

class ImageService(object):
    """
    Base class for image services. It has a `download` method, a `description` string,
    a license_link string and an `availability_area` string. ImageService objects may
    be compared and ordered by their names.

    Each child class should define its strings and a `_url` method, which returns a URL
    from `coordinates`, `width` and `height` parameters.
    """

    name:str
    description:str
    license_link:str
    availability_area:str
    max_size:int = 2**DOWNLOAD_RES
    world_image:numpy.ndarray
    degree_step:float
    settings:Settings
    _instances:list = []
    _downloading:bool = False
    OCEAN = numpy.array([106, 106, 106]) # Ocean color

    def __init__(self, *args, **kwargs):
        self.settings = Settings()
        self._register(self)
        self._load_data()

    def __gt__(self, other):
        return self.name > other.name
    
    def __ge__(self, other):
        return self.name >= other.name

    def __eq__(self, other):
        return self.name == other.name
    
    def __le__(self, other):
        return self.name <= other.name
    
    def __lt__(self, other):
        return self.name < other.name

    @staticmethod
    def _register(instance):
        ImageService._instances.append(instance)

    @staticmethod
    def _load_data():
        def download_data():
            nonlocal contents
            ImageService._downloading = True
            try:
                r = requests.get(contents.html_url.replace('blob', 'raw/refs/heads'))
            except requests.RequestException as e:
                print(_('Could not download world data due to connection error:'), e)
                ImageService._downloading = False
                return
            if r.status_code == 200:
                with tempfile.TemporaryDirectory(prefix='utilpaisagem-') as temp_dir:
                    file_path = Path(temp_dir) / 'GRAY_HR_SR_W.tif'
                    with open(file_path, 'wb') as temp_file:
                        temp_file.write(r.content)
                    with open(file_path, 'rb') as temp_file:
                        if hashlib.file_digest(temp_file, 'sha256').hexdigest() == sha256:
                            if not world_data_dir.exists():
                                world_data_dir.mkdir(parents=True)
                            # shutil.copyfile(file_path, world_data_dir / 'GRAY_HR_SR_W.tif')
                            with open(world_data_dir / 'GRAY_HR_SR_W.tif', 'wb') as dest_file:
                                temp_file.seek(0)
                                dest_file.write(temp_file.read())
                            with open(world_data_dir / 'GRAY_HR_SR_W.sha', 'w') as sha_file:
                                sha_file.write(sha256)
                            for instance in ImageService._instances:
                                if not hasattr(instance, 'degree_step'):
                                    try:
                                        instance.world_image = cv2.imread(world_data_dir / 'GRAY_HR_SR_W.tif')
                                        instance.degree_step = instance.world_image.shape[0] / 180
                                    except AttributeError:
                                        print(_('Could not load world data. Will retry next time.'))
                                        (world_data_dir / 'GRAY_HR_SR_W.sha', 'w').unlink()
                            print(_('World data has been set up and loaded.'))
                        else:
                            print(f'{hashlib.file_digest(temp_file, 'sha256').hexdigest()} != {sha256}')


        try:
            repository = GitHub().repository('leandroarndt', 'util-paisagem-resources')
            contents = repository.file_contents('resources/world_data/GRAY_HR_SR_W.tif')
        except (ForbiddenError, NotFoundError) as e:
            print(_('Could not retrieve world data due to Github error:'), e)
            ImageService._downloading = False
            if (world_data_dir / 'GRAY_HR_SR_W.tif').exists():
                for instance in ImageService._instances:
                    if not hasattr(instance, 'degree_step'):
                        instance.world_image = cv2.imread(world_data_dir / 'GRAY_HR_SR_W.tif')
                        instance.degree_step = instance.world_image.shape[0] / 180
                        print(_('Loaded previously downloaded world data for {name}.').format(name=instance.name))
                return
            return
        sha256 = contents.decoded.decode('UTF-8').split('sha256:')[1].split('\n')[0]
        if (world_data_dir / 'GRAY_HR_SR_W.tif').exists() and \
            (world_data_dir / 'GRAY_HR_SR_W.sha').exists():
            with open(world_data_dir / 'GRAY_HR_SR_W.sha') as sha_file:
                if sha256 == sha_file.read():
                    for instance in ImageService._instances:
                        instance.world_image = cv2.imread(world_data_dir / 'GRAY_HR_SR_W.tif')
                        instance.degree_step = instance.world_image.shape[0] / 180
                    print(_('Loaded world data for {name}.').format(name=instance.name))
                    return
                if not ImageService._downloading:
                    print(_('More recent world data exists. Downloading...'))
        elif not ImageService._downloading:
            print(_('Downloading world data...'))
        thread = Thread(target=download_data)
        thread.start()

    def _get_url(self, coordinates:Coordinates, width:int, height:int):
        """
        Returns a downloadable URL from `coordinates`, `width` and `height`.
        Should be rewritten for every child class.
        """
        pass

    def _trim(self, coordinates, height:int) -> list:
        """
        Trims image dimensions to be at most self.max_size.
        Returns (width, height).
        """

        if height > self.max_size: height = self.max_size
        width = abs(height * (coordinates.lon_left - coordinates.lon_right) / (coordinates.lat_top - coordinates.lat_bottom))
        if width > self.max_size:
            height = height * self.max_size / width
            width = self.max_size
        
        return int(width), int(height)

    def can_download(self, coordinates:Coordinates) -> bool:
        """
        Tells wether `coordinates` can be downloaded by the image service.
        This method should be overriden by each `ImageService` class, since
        the base method only checks for ocean tiles.

        Arguments:
            coordinates(Coordinates): coordinates to be tested for download
        """
        if self.settings.download_ocean:
            return True
        if hasattr(self, 'degree_step'):
            pixel_top = math.floor((-coordinates.lat_top + 90) * self.degree_step)
            pixel_bottom = math.ceil((-coordinates.lat_bottom + 90) * self.degree_step)
            pixel_left = math.floor((coordinates.lon_left + 180) * self.degree_step)
            pixel_right = math.ceil((coordinates.lon_right + 180) * self.degree_step)
            return not numpy.all(self.world_image[pixel_top:pixel_bottom,pixel_left:pixel_right] \
                == ImageService.OCEAN)
        return True

    def download(self, file:Path, coordinates:Coordinates, height:int):
        """
        Downloads an image from `coordinates` with `height` pixels and writes it
        as `file`.

        Args:
            file: full file name with path.
            coordinates: coordinates as a Coordinates instance.
            height: image height in pixels. Width is calculated from this and the
                coordinates latitude/longitude ratio.
        """
        width, height = self._trim(coordinates, height)

        url = self._get_url(coordinates, width, height)

        exception = None
        try:
            response = request.urlretrieve(url, filename=file)
            assert response[1]['Content-Type'] == 'image/png'
        except URLError as e:
            exception = e
            print('URLError:', e)
        except ContentTooShortError as e:
            exception = e
            print(f'Content too short: "{url}" did not return its full contents.')
        except AssertionError as e:
            exception = e
            print(f'Failed to download PNG image from "{url}" into "{file}".')
        else:
            return None, True
        if height > 2**MIN_RES:
            print('Retrying download with lower resolution...')
            return exception, self.download(file, coordinates, height/2)[1]
        return exception, False

class _ArcGIS(ImageService):
    def __init__(self, *args, **kwargs):
        self.name = 'ArcGIS'
        self.description = _('ArcGIS worldwide service under restrictive license')
        self.license_link = 'https://www.esri.com/en-us/legal/terms/full-master-agreement'
        self.availability_area = _('worldwide')
        self.max_size = 4096
        super().__init__(*args, **kwargs)

    def can_download(self, coordinates:Coordinates):
        if super().can_download(coordinates=coordinates):
            if coordinates.lat_top > 86 or coordinates.lat_bottom < -86:
                return False
            return True
        return False

    def _get_url(self, coordinates:Coordinates, width:int, height:int) -> str:
        return f'https://services.arcgisonline.com/arcgis/rest/services/World_Imagery/MapServer/export?bbox={coordinates.lon_left},{coordinates.lat_top},{coordinates.lon_right},{coordinates.lat_bottom}&bboxSR=4326&imageSR=4326&size={width},{height}&format=png24&f=image'

class _PNOA(ImageService):
    def __init__(self, *args, **kwargs):
        self.name = 'PNOA'
        self.description = _('Plan Nacional de Ortofotografía Aérea by Instituto Geográfico Nacional (CC-BY 4.0)')
        self.license_link = 'https://creativecommons.org/licenses/by/4.0/'
        self.availability_area = _('Spain')
        super().__init__(*args, **kwargs)
    
    def can_download(self, coordinates:Coordinates) -> bool:
        # https://www.ign.es/wms-inspire/pnoa-ma?Request=GetCapabilities&Service=WMS
        if super().can_download(coordinates=coordinates):
            return coordinates.lon_left >= -19.0 and \
                coordinates.lat_bottom >= 27.0 and \
                coordinates.lon_right <= 5.0 and \
                coordinates.lat_top <= 44.0
        return False

    def _get_url(self, coordinates:Coordinates, width:int, height:int) -> str:
        # return f'https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS|VERSION=1.1.1|REQUEST=GetMap|LAYERS=OI.OrthoimageCoverage|SRS=EPSG:4326|BBOX={coordinates.lon_left},{coordinates.lat_top},{coordinates.lon_right},{coordinates.lat_bottom}|WIDTH={width}|HEIGHT={height}|FORMAT=image/png'
        return f'https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS|VERSION=1.3.0|REQUEST=GetMap|LAYERS=OI.OrthoimageCoverage|CRS=EPSG:4326|BBOX={coordinates.lon_left},{coordinates.lat_top},{coordinates.lon_right},{coordinates.lat_bottom}|WIDTH={width}|HEIGHT={height}|FORMAT=image/png'

class _USGS(ImageService):
    def __init__(self, *args, **kwargs):
        self.name = 'USGS'
        self.description = _('U.S. Geographical Survey (public domain)')
        self.license_link = 'https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits'
        self.availability_area = _('USA')
        super().__init__(*args, **kwargs)
    
    #TODO: _USGS.can_download()
    # def can_download(self, coordinates:Coordinates) -> bool:
    #     return True
    
    def _get_url(self, coordinates:Coordinates, width:int, height:int) -> str:
        return f'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/export?bbox={coordinates.lon_left},{coordinates.lat_top},{coordinates.lon_right},{coordinates.lat_bottom}&bboxSR=4326&size={height},{width}&imageSR=4326&format=png24&f=image'

class _Bayern(ImageService):
    def __init__(self, *args, **kwargs):
        self.name = 'Geobaisdaten Bayern'
        self.description = _('Kostenfreie Geodaten der Bayerischen Vermessungsverwaltung')
        self.license_link = 'https://creativecommons.org/licenses/by/4.0/deed.de'
        self.availability_area = _('Bavaria (Deutschland)')
        super().__init__(*args, **kwargs)

    #TODO: _Bayern.can_download()
    # def can_download(self, coordinates:Coordinates) -> bool:
    #     return True
    
    def _get_url(self, coordinates:Coordinates, width:int, height:int) -> str:
        return f''

# There is no need for a singleton. This list is only a centralized place
# for image service classes stored in order to facilitate GUI development.
_IMAGE_SERVICES = [
    _ArcGIS(),
    # _PNOA(), # Not working. No photoscenery tool for FG can get its images
    _USGS(),
    # _Bayern(), # TODO
]

IMAGE_SERVICES:MutableMapping[str, ImageService] = OrderedDict()
_IMAGE_SERVICES.sort()
for im in _IMAGE_SERVICES:
    IMAGE_SERVICES[im.name] = im