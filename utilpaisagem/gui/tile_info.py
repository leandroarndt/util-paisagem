import tkinter as tk
from tkinter import ttk
from threading import Thread
from PIL import Image, ImageTk
from babel.numbers import format_decimal, format_number
from utilpaisagem.gui.common import PADDING, HEADING_FONT, LOCALE
from utilpaisagem.scenery.tile import Tile

class TileInfo(object):
    tile:Tile

    # GUI
    window:tk.Toplevel
    header_label:ttk.Label
    coordinates_label:ttk.Label
    status_label:ttk.Label
    status_info:ttk.Label
    path_label:ttk.Label
    path_info:ttk.Label
    resolution_label:ttk.Label
    resolution_info:ttk.Label
    format_label:ttk.Label
    format_info:ttk.Label
    expected_dimensions:tuple[int,int]
    dimensions_label:ttk.Label
    dimensions_info:ttk.Label
    size_label:ttk.Label
    size_info:ttk.Label
    failures_label:ttk.Label
    failures_info:ttk.Label
    protected_label:ttk.Label
    protected_info:ttk.Label
    no_files_label:ttk.Label
    image_label:ttk.Label
    miniature:ImageTk.PhotoImage
    miniature_container:tk.Label
    buttons_frame:ttk.Frame
    show_image_button:ttk.Button
    close_button:ttk.Button

    def __init__(self, master, index, *args, **kwargs):
        self.tile = Tile(index)
        self.window = tk.Toplevel(master, padx=PADDING, pady=PADDING, *args, **kwargs)
        self.window.title(_('Information for tile {tile}').format(tile=index))
        self.header_label = ttk.Label(
            self.window,
            text=_('Information for tile {tile}').format(tile=index),
            font=HEADING_FONT,
            anchor=tk.CENTER,
        )
        self.coordinates_label = ttk.Label(
            self.window,
            text='\n'.join((
                _('Latitude: {lat_top} to {lat_bottom}.').format(
                    lat_top=format_decimal(self.tile.coordinates.lat_top, locale=LOCALE),
                    lat_bottom=format_decimal(self.tile.coordinates.lat_bottom, locale=LOCALE)
                ),
                _('Longitude: {lon_left} to {lon_right}.').format(
                    lon_left=format_decimal(self.tile.coordinates.lon_left, locale=LOCALE),
                    lon_right=format_decimal(self.tile.coordinates.lon_right, locale=LOCALE),
                ),
            )),
            anchor=tk.CENTER,
        )
        self.path_label = ttk.Label(
            self.window,
            text=_('Tile path:'),
        )
        self.path_info = ttk.Label(
            self.window,
            text=self.tile.get_path(),
        )
        self.header_label.grid(column=0, row=0, columnspan=2, sticky=tk.W+tk.E)
        self.coordinates_label.grid(column=0, row=1, columnspan=2, sticky=tk.W+tk.E)
        self.path_label.grid(column=0, row=2, sticky=tk.E)
        self.path_info.grid(column=1, row=2, sticky=tk.W)
        if self.tile.files_exist():
            self.format_label = ttk.Label(
                self.window,
                text=_('File format:'),
            )
            self.format_info = ttk.Label(
                self.window,
                text=self.tile.get_format().upper(),
            )
            self.expected_dimensions = self.tile.get_image_size()
            self.dimensions_label = ttk.Label(
                self.window,
                text=_('Calculated dimensions:'),
            )
            self.dimensions_info = ttk.Label(
                self.window,
                text=f'{format_number(self.expected_dimensions[0], locale=LOCALE)} x \
{format_number(self.expected_dimensions[1], locale=LOCALE)}',
            )
            self.size_label = ttk.Label(
                self.window,
                text=_('Image file size:'),
            )
            display_size = self.tile.get_size() / 1024
            if display_size >= 1024:
                display_size = '{size} MB.'.format(
                    size=format_decimal(display_size / 1024),
                )
            else:
                display_size = '{size} KB.'.format(
                    size=format_decimal(display_size),
                )
            self.size_info = ttk.Label(
                self.window,
                text=display_size,
            )
            self.status_label = ttk.Label(
                self.window,
                text=_('Download status:'),
            )
            self.status_info = ttk.Label(
                self.window,
                text=_('downloaded with failures.') if self.tile.is_failed() else _('success.'),
            )
            self.format_label.grid(column=0, row=3, sticky=tk.E)
            self.format_info.grid(column=1, row=3, sticky=tk.W)
            self.dimensions_label.grid(column=0, row=4, sticky=tk.E)
            self.dimensions_info.grid(column=1, row=4, sticky=tk.W)
            self.size_label.grid(column=0, row=5, sticky=tk.E)
            self.size_info.grid(column=1, row=5, sticky=tk.W)
            self.status_label.grid(column=0, row=6, sticky=tk.E)
            self.status_info.grid(column=1, row=6, sticky=tk.W)
            if self.tile.is_failed():
                self.divisions_label = ttk.Label(
                    self.window,
                    text=_('Download image division:')
                )
                self.division_info = ttk.Label(
                    self.window,
                   text= _('{lines} lines, {columns} columns.').format(
                        lines=self.tile.get_lines(),
                        columns=self.tile.get_columns(),
                    )
                )
                failures = self.tile.get_failures()
                failures_text = str(f'({failures[0][0]+1},{failures[0][1]+1})')
                for f in failures[1:]:
                    failures_text = ', '.join((failures_text, f'({f[0]+1},{f[1]+1})'))
                self.failures_label = ttk.Label(
                    self.window,
                    text=_('Download failures:'),
                )
                self.failures_info = ttk.Label(
                    self.window,
                    text=failures_text
                )
                self.divisions_label.grid(column=0, row=7, sticky=tk.E)
                self.division_info.grid(column=1, row=7, sticky=tk.W)
                self.failures_label.grid(column=0, row=8, sticky=tk.E)
                self.failures_info.grid(column=1, row=8, sticky=tk.W)
            self.protected_label = ttk.Label(
                self.window,
                text=_('Protected tile:'),
            )
            self.protected_info = ttk.Label(
                self.window,
                text=_('yes.') if self.tile.is_protected() else _('no.'),
            )
            self.protected_label.grid(column=0, row=9, sticky=tk.E)
            self.protected_info.grid(column=1, row=9, sticky=tk.W)
        else:
            self.no_files_label = ttk.Label(
                self.window,
                text=_('No files found for tile {tile}.').format(
                    tile=index
                ),
            )
            self.no_files_label.grid(column=0, row=98, columnspan=2, sticky=tk.W+tk.E)
        self.buttons_frame = ttk.Frame(
            self.window,
        )
        self.show_image_button = ttk.Button(
            self.buttons_frame,
            text=_('Show tile image'),
            command=self.show_image,
            state=tk.DISABLED if hasattr(self, 'no_files_label') else tk.NORMAL,
        )
        self.close_button = ttk.Button(
            self.buttons_frame,
            text=_('Close'),
            command=self.window.destroy,
        )
        self.buttons_frame.grid(column=0, row=99, columnspan=2, pady=PADDING)
        self.show_image_button.grid(column=0, row=0, sticky=tk.W+tk.E)
        self.close_button.grid(column=1, row=0, sticky=tk.W+tk.E)

    def show_image(self):
        def show():
            try:
                self.show_image_button.config(text=_('Loading image...'))
                self.show_image_button.config(state=tk.DISABLED)
                size_limit = Image.MAX_IMAGE_PIXELS
                Image.MAX_IMAGE_PIXELS = self.expected_dimensions[0] * self.expected_dimensions[1]
                self.image = Image.open(self.tile.get_image_path())
                Image.MAX_IMAGE_PIXELS = size_limit
                self.image.thumbnail((512,512))
                self.miniature = ImageTk.PhotoImage(self.image)
                self.image_label = ttk.Label(
                    self.window,
                    text=_('Tile image:'),
                )
                self.miniature_container = tk.Label(self.window, image=self.miniature)
                self.image_label.grid(column=0, row=10, columnspan=2)
                self.miniature_container.grid(column=0, row=11, columnspan=2, sticky=tk.W+tk.E)
                self.show_image_button.config(text=_('Image loaded.'))
            except FileNotFoundError:
                tk.messagebox.showerror(
                    _('Cannot display image'),
                    _('Cannot display image for tile {tile}: file not found.').format(
                        tile=self.tile.index,
                    ),
                )
                self.show_image_button.config(text=_('Cannot load image.'))
            except Image.DecompressionBombError:
                tk.messagebox.showerror(
                    _('Cannot display image'),
                    _('Cannot display image for tile {tile}: size exceeds limit ({limit} pixels).').format(
                        tile=self.tile.index,
                        limit=format_number(Image.MAX_IMAGE_PIXELS, locale=LOCALE),
                    ),
                )
                self.show_image_button.config(text=_('Cannot load image.'))

        if hasattr(self, 'expected_dimensions'):
            thread = Thread(target=show)
            thread.start()
