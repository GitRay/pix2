import os
import shutil
import sys
import tempfile
import unittest
from io import BytesIO

# make sure bin directory is in path
sys.path.append(os.path.join(os.pardir, 'bin'))


class TestCompatMethods(unittest.TestCase):
    def test_query_parser(self):
        from Application import Application
        app = Application()
        environ = {
            'QUERY_STRING': 'album=girls&pic=IMG_20130512_103812.jpg&control=next',
            'REQUEST_METHOD': 'GET',
            'wsgi.input': BytesIO(b''),
        }
        form = app._parseForm(environ)
        self.assertEqual(app._getArg(form, 'album'), 'girls')
        self.assertEqual(app._getArg(form, 'pic'), 'IMG_20130512_103812.jpg')
        self.assertEqual(app._getArg(form, 'control'), 'next')
        self.assertEqual(app._getArg(form, 'missing'), '')

    def test_query_parser_decodes_plus_and_percent(self):
        from Application import Application
        app = Application()
        environ = {
            'QUERY_STRING': 'album=Girl+Subalbum+With+Space+In+Name&pic=Afghan%20Girl%20Space%20In%20Name.jpg',
            'REQUEST_METHOD': 'GET',
            'wsgi.input': BytesIO(b''),
        }
        form = app._parseForm(environ)
        self.assertEqual(app._getArg(form, 'album'), 'Girl Subalbum With Space In Name')
        self.assertEqual(app._getArg(form, 'pic'), 'Afghan Girl Space In Name.jpg')

    def test_post_form_parser(self):
        from Application import Application
        app = Application()
        body = b'album=boys&pic=1370366193_1ace76e049_b_d.jpg'
        environ = {
            'QUERY_STRING': '',
            'REQUEST_METHOD': 'POST',
            'CONTENT_LENGTH': str(len(body)),
            'CONTENT_TYPE': 'application/x-www-form-urlencoded',
            'wsgi.input': BytesIO(body),
        }
        form = app._parseForm(environ)
        self.assertEqual(app._getArg(form, 'album'), 'boys')
        self.assertEqual(app._getArg(form, 'pic'), '1370366193_1ace76e049_b_d.jpg')

    def test_extensionless_jpeg_is_detected(self):
        from Pic import Pic, guess_image_type
        import wsgiref.simple_server

        source = os.path.abspath(os.path.join(
            os.pardir, 'test_album', 'girls', 'IMG_20130512_103812.jpg'
        ))
        self.assertEqual(guess_image_type(source), 'jpeg')

        album_dir = os.path.abspath(os.path.join(os.pardir, 'test_album', 'other'))
        handle, temp_path = tempfile.mkstemp(prefix='pix2_noext_', dir=album_dir)
        os.close(handle)
        pickle_path = None
        try:
            shutil.copyfile(source, temp_path)
            self.assertEqual(guess_image_type(temp_path), 'jpeg')
            this_handler = wsgiref.simple_server.ServerHandler(
                sys.stdin, sys.stdout, sys.stderr, os.environ
            )
            this_Pic = Pic(this_handler.start_response, temp_path)
            self.assertTrue(this_Pic.isPic)
            pickle_path = Pic.getPicklePath(temp_path)
        finally:
            if os.path.isfile(temp_path):
                os.remove(temp_path)
            if pickle_path and os.path.isfile(pickle_path):
                os.remove(pickle_path)

    def _assert_thumbnail_has_contrast(self, pic_path):
        from Pic import Pic
        from PIL import Image
        import wsgiref.simple_server

        this_handler = wsgiref.simple_server.ServerHandler(
            sys.stdin, sys.stdout, sys.stderr, os.environ
        )
        this_Pic = Pic(this_handler.start_response, pic_path)
        thumb_path = this_Pic.resizedDict['thumb']['path']
        if os.path.isfile(thumb_path):
            os.remove(thumb_path)
        pic_iterator = this_Pic.spitOutResizedImage('thumb')
        jpeg_bytes = b''.join(pic_iterator)
        pic_iterator.close()
        self.assertTrue(b'JFIF' in jpeg_bytes)
        thumb = Image.open(thumb_path)
        low, high = thumb.convert('L').getextrema()
        self.assertLess(low, 80)
        self.assertGreater(high - low, 80)

    def test_16bit_scale_keeps_stored_exposure(self):
        from Pic import _scale_to_8bit
        from PIL import Image

        # A 16-bit file whose brightest sample is well below 65535 should stay
        # dark. Stretching it to full white would change the stored exposure.
        source = Image.new('I;16', (4, 1))
        for index, value in enumerate((0, 1000, 20000, 30000)):
            source.putpixel((index, 0), value)
        scaled = _scale_to_8bit(source)
        pixels = [scaled.getpixel((index, 0)) for index in range(4)]
        self.assertEqual(pixels, [0, 3, 77, 116])
        self.assertLess(scaled.getextrema()[1], 200)

        full_scale = Image.new('I;16', (2, 1))
        full_scale.putpixel((0, 0), 0)
        full_scale.putpixel((1, 0), 65535)
        scaled_full = _scale_to_8bit(full_scale)
        self.assertEqual(
            [scaled_full.getpixel((0, 0)), scaled_full.getpixel((1, 0))],
            [0, 255],
        )

        import Setup
        convert = Setup.pathToConvert if os.path.isfile(Setup.pathToConvert) else None
        if convert:
            import subprocess
            import tempfile
            handle, source_path = tempfile.mkstemp(suffix='.tif')
            os.close(handle)
            output_path = source_path + '.8.tif'
            try:
                source.save(source_path)
                subprocess.check_call([convert, source_path, '-depth', '8', output_path])
                imagemagick = Image.open(output_path).convert('L')
                self.assertEqual(
                    [imagemagick.getpixel((index, 0)) for index in range(4)],
                    pixels,
                )
            finally:
                if os.path.isfile(source_path):
                    os.remove(source_path)
                if os.path.isfile(output_path):
                    os.remove(output_path)

    def test_16bit_tiff_thumbnail_has_contrast(self):
        pic_path = os.path.abspath(os.path.join(
            os.pardir, 'test_album', 'girls', 'ray_img904.tif'
        ))
        self._assert_thumbnail_has_contrast(pic_path)

    def test_16bit_stella_tiff_thumbnail_has_contrast(self):
        pic_path = os.path.abspath(os.path.join(
            os.pardir, 'test_album', 'other',
            'Stella, on back - Q.A.C. Speech Day - June 14, 1975 L. to R. Two male teachers, Mrs. Elhhetih, Mrs. Lacey, Mde De Nehludoff, Y.T., Mrs. Bisade, Mrs. Abdullehi - principal - and Mrs. Abbe Kyari - wife of the then Governor of Keduna State.tif'
        ))
        self._assert_thumbnail_has_contrast(pic_path)


if __name__ == '__main__':
    unittest.main()
