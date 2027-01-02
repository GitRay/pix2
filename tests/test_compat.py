import os
import shutil
import subprocess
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

    def _wsgi_request(self, query, method='GET', body=b'', content_type=''):
        from Application import Application
        app = Application()
        captured = {}

        def start_response(status, headers):
            captured['status'] = status

        environ = {
            'PATH_INFO': '/',
            'QUERY_STRING': query,
            'REQUEST_METHOD': method,
            'CONTENT_LENGTH': str(len(body)),
            'CONTENT_TYPE': content_type,
            'wsgi.input': BytesIO(body),
        }
        result = app(environ, start_response)
        try:
            data = b''.join(result)
        finally:
            close = getattr(result, 'close', None)
            if close is not None:
                close()
        return captured.get('status', ''), data

    def test_normal_album_and_picture_requests_still_work(self):
        status, data = self._wsgi_request('album=girls')
        self.assertTrue(status.startswith('200'))
        self.assertIn(b'girls', data)

        status, data = self._wsgi_request(
            'album=girls/Girl+Subalbum+With+Space+In+Name'
        )
        self.assertTrue(status.startswith('200'))

        status, data = self._wsgi_request(
            'album=girls&pic=IMG_20130512_103812.jpg'
        )
        self.assertTrue(status.startswith('200'))

        status, data = self._wsgi_request(
            'pict_creator=thumb&pict_path=girls/IMG_20130512_103812.jpg'
        )
        self.assertTrue(status.startswith('200'))
        self.assertIn(b'JFIF', data)

    def test_oversized_post_is_rejected_without_reading_body(self):
        from Application import Application
        app = Application()
        body = BytesIO(b'album=girls&' + b'x' * (Application.MAX_FORM_BYTES + 10))
        environ = {
            'QUERY_STRING': '',
            'REQUEST_METHOD': 'POST',
            'CONTENT_LENGTH': str(Application.MAX_FORM_BYTES + 20),
            'CONTENT_TYPE': 'application/x-www-form-urlencoded',
            'wsgi.input': body,
        }
        with self.assertRaises(ValueError):
            app._parseForm(environ)
        self.assertEqual(body.tell(), 0)

        status, data = self._wsgi_request(
            '',
            method='POST',
            body=b'album=girls&' + b'x' * Application.MAX_FORM_BYTES,
            content_type='application/x-www-form-urlencoded',
        )
        self.assertTrue(status.startswith('400'))
        self.assertEqual(data, b'Bad Request')

    def test_too_many_form_fields_are_rejected(self):
        from Application import Application
        fields = '&'.join('f{}=1'.format(index) for index in range(Application.MAX_FORM_FIELDS + 1))
        with self.assertRaises(ValueError):
            Application()._parseForm({
                'QUERY_STRING': fields,
                'REQUEST_METHOD': 'GET',
                'wsgi.input': BytesIO(b''),
            })
        status, data = self._wsgi_request(fields)
        self.assertTrue(status.startswith('400'))
        self.assertEqual(data, b'Bad Request')

    def test_paths_outside_the_album_are_rejected(self):
        for query in (
            'album=../bin',
            'album=girls&pic=../../bin/Setup.py',
            'pict_creator=thumb&pict_path=../bin/Setup.py',
            'download=jpeg&pict_path=/etc/passwd',
            'random=1&album=../',
        ):
            status, data = self._wsgi_request(query)
            self.assertTrue(status.startswith('404'), query)
            self.assertEqual(data, b'Not Found')

    def _pic_for_path(self, pic_path):
        from Pic import Pic
        import wsgiref.simple_server

        this_handler = wsgiref.simple_server.ServerHandler(
            sys.stdin, sys.stdout, sys.stderr, os.environ
        )
        return Pic(this_handler.start_response, pic_path)

    def _remove_pic_files(self, pic_path, pickle_path):
        from Pic import Pic

        if pickle_path and os.path.isfile(pickle_path):
            os.remove(pickle_path)
        if pic_path and os.path.isfile(pic_path):
            cache_guess = Pic.getPicklePath(pic_path)
            if os.path.isfile(cache_guess):
                os.remove(cache_guess)
            os.remove(pic_path)

    def test_extensionless_jpeg_is_detected(self):
        from Pic import Pic, identify_image_format

        source = os.path.abspath(os.path.join(
            os.pardir, 'test_album', 'girls', 'IMG_20130512_103812.jpg'
        ))
        self.assertEqual(identify_image_format(source), 'JPEG')

        album_dir = os.path.abspath(os.path.join(os.pardir, 'test_album', 'other'))
        handle, temp_path = tempfile.mkstemp(prefix='pix2_noext_', dir=album_dir)
        os.close(handle)
        pickle_path = None
        try:
            shutil.copyfile(source, temp_path)
            self.assertEqual(identify_image_format(temp_path), 'JPEG')
            this_Pic = self._pic_for_path(temp_path)
            self.assertTrue(this_Pic.isPic)
            pickle_path = Pic.getPicklePath(temp_path)
        finally:
            self._remove_pic_files(temp_path, pickle_path)

    def test_extensionless_jpeg_matches_jpg_in_image_formats(self):
        from Pic import Pic
        import Setup

        source = os.path.abspath(os.path.join(
            os.pardir, 'test_album', 'girls', 'IMG_20130512_103812.jpg'
        ))
        album_dir = os.path.abspath(os.path.join(os.pardir, 'test_album', 'other'))
        handle, temp_path = tempfile.mkstemp(prefix='pix2_noext_', dir=album_dir)
        os.close(handle)
        pickle_path = None
        original_formats = Setup.image_formats
        try:
            shutil.copyfile(source, temp_path)
            Setup.image_formats = ['JPG']
            this_Pic = self._pic_for_path(temp_path)
            self.assertTrue(this_Pic.isPic)
            pickle_path = Pic.getPicklePath(temp_path)
        finally:
            Setup.image_formats = original_formats
            self._remove_pic_files(temp_path, pickle_path)

    def test_extensionless_format_follows_image_formats(self):
        from Pic import Pic, identify_image_format
        from PIL import Image
        import Setup

        album_dir = os.path.abspath(os.path.join(os.pardir, 'test_album', 'other'))
        handle, temp_path = tempfile.mkstemp(prefix='pix2_webp_', dir=album_dir)
        os.close(handle)
        pickle_path = None
        original_formats = Setup.image_formats
        try:
            Image.new('RGB', (8, 8), (20, 40, 60)).save(temp_path, 'WEBP')
            self.assertEqual(identify_image_format(temp_path), 'WEBP')
            rejected = self._pic_for_path(temp_path)
            self.assertFalse(rejected.isPic)

            Setup.image_formats = list(original_formats) + ['WEBP']
            accepted = self._pic_for_path(temp_path)
            self.assertTrue(accepted.isPic)
            pickle_path = Pic.getPicklePath(temp_path)
        finally:
            Setup.image_formats = original_formats
            self._remove_pic_files(temp_path, pickle_path)

    def test_named_movie_is_not_treated_as_picture(self):
        album_dir = os.path.abspath(os.path.join(os.pardir, 'test_album', 'other'))
        movie_path = os.path.join(album_dir, 'pix2_named_movie.mp4')
        bare_path = os.path.join(album_dir, 'pix2_bare_movie')
        try:
            # A movie header is enough. Identification must not need the payload.
            header = b'\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2'
            with open(movie_path, 'wb') as movie_file:
                movie_file.write(header)
            with open(bare_path, 'wb') as movie_file:
                movie_file.write(header)
            self.assertFalse(self._pic_for_path(movie_path).isPic)
            self.assertFalse(self._pic_for_path(bare_path).isPic)
        finally:
            self._remove_pic_files(movie_path, None)
            self._remove_pic_files(bare_path, None)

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

    def _run_cgi(self, query, method='GET', body=b'', content_type=''):
        cgi_path = os.path.abspath(os.path.join(os.pardir, 'bin', 'index.cgi'))
        environ = os.environ.copy()
        environ.update({
            'GATEWAY_INTERFACE': 'CGI/1.1',
            'REQUEST_METHOD': method,
            'QUERY_STRING': query,
            'PATH_INFO': '/index.cgi',
            'SCRIPT_NAME': '/index.cgi',
            'SERVER_NAME': 'localhost',
            'SERVER_PORT': '80',
            'SERVER_PROTOCOL': 'HTTP/1.0',
            'CONTENT_LENGTH': str(len(body)),
            'CONTENT_TYPE': content_type,
        })
        completed = subprocess.run(
            [sys.executable, cgi_path],
            input=body,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=environ,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr.decode('utf-8', 'replace'))
        header, separator, response_body = completed.stdout.partition(b'\r\n\r\n')
        self.assertEqual(separator, b'\r\n\r\n')
        status_line = header.split(b'\r\n', 1)[0]
        self.assertTrue(status_line.startswith(b'Status: '), status_line)
        return status_line, header, response_body

    def test_cgi_album_page_and_thumbnail(self):
        status, headers, body = self._run_cgi('album=girls')
        self.assertTrue(status.startswith(b'Status: 200'), status)
        self.assertIn(b'text/html', headers.lower())
        self.assertIn(b'girls', body)

        status, headers, body = self._run_cgi(
            'pict_creator=thumb&pict_path=girls/IMG_20130512_103812.jpg'
        )
        self.assertTrue(status.startswith(b'Status: 200'), status)
        self.assertIn(b'image/jpeg', headers.lower())
        self.assertTrue(body.startswith(b'\xff\xd8'))
        self.assertIn(b'JFIF', body[:128 * 1024])

    def test_cgi_post_and_rejected_album_path(self):
        status, headers, body = self._run_cgi(
            '',
            method='POST',
            body=b'album=boys',
            content_type='application/x-www-form-urlencoded',
        )
        self.assertTrue(status.startswith(b'Status: 200'), status)
        self.assertIn(b'boys', body)

        status, headers, body = self._run_cgi('album=../bin')
        self.assertTrue(status.startswith(b'Status: 404'), status)
        self.assertEqual(body, b'Not Found')


if __name__ == '__main__':
    unittest.main()
