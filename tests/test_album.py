import os
import shutil
import sys
import tempfile
import unittest
from io import BytesIO

# make sure bin directory is in path
sys.path.append(os.path.join(os.pardir, 'bin'))


class TestAlbumMetaOrder(unittest.TestCase):
    def _album(self, name):
        from Album import Album
        import wsgiref.simple_server

        handler = wsgiref.simple_server.ServerHandler(
            sys.stdin, sys.stdout, sys.stderr, os.environ
        )
        album_dir = os.path.abspath(os.path.join(os.pardir, 'test_album', name))
        return Album(album_dir, handler.start_response)

    def test_meta_lines_with_equals_set_picture_order(self):
        # The sample .meta files list pictures in an order that differs from
        # the filename sort. Lines with '=' should come first, in file order.
        girls = [pic.getFileName() for pic in self._album('girls').getPics()]
        self.assertEqual(girls[:3], [
            '8339818711_7ca48ebfaa_b_d.jpg',
            '5983003234_d00ec0f2f6_b_d.jpg',
            '3168492054_f3e460f2a5_z_d.jpg',
        ])

        boys = [pic.getFileName() for pic in self._album('boys').getPics()]
        self.assertEqual(boys[:2], [
            '5313806920_e9c3cb19f1_b_d.jpg',
            '1370366193_1ace76e049_b_d.jpg',
        ])

    def test_pictures_missing_from_meta_follow_in_alphabetical_order(self):
        girls = [pic.getFileName() for pic in self._album('girls').getPics()]
        self.assertEqual(girls[3:], [
            'IMG_20130512_103812.jpg',
            'ray_img904.tif',
        ])

        boys = [pic.getFileName() for pic in self._album('boys').getPics()]
        self.assertEqual(boys[2:], ['ray_img882.tif'])

    def test_album_without_meta_lists_pictures_alphabetically(self):
        album_dir = os.path.abspath(os.path.join(os.pardir, 'test_album', 'other'))
        self.assertFalse(os.path.exists(os.path.join(album_dir, '.meta')))

        # other has no .meta file. Reverse directory order would put the
        # Stella TIFF first; alphabetical order puts DSC00101.JPG first.
        other = [pic.getFileName() for pic in self._album('other').getPics()]
        self.assertEqual(other, [
            'DSC00101.JPG',
            'Stella, on back - Q.A.C. Speech Day - June 14, 1975 L. to R. Two male teachers, Mrs. Elhhetih, Mrs. Lacey, Mde De Nehludoff, Y.T., Mrs. Bisade, Mrs. Abdullehi - principal - and Mrs. Abbe Kyari - wife of the then Governor of Keduna State.tif',
            'ice_is_food.psd',
        ])

    def test_meta_line_without_equals_does_not_set_order(self):
        source = os.path.abspath(os.path.join(
            os.pardir, 'test_album', 'girls', '3168492054_f3e460f2a5_z_d.jpg'
        ))
        album_dir = tempfile.mkdtemp(
            prefix='pix2_meta_order_',
            dir=os.path.abspath(os.path.join(os.pardir, 'test_album')),
        )
        try:
            for name in ('aaa.jpg', 'mmm.jpg', 'zzz.jpg'):
                shutil.copyfile(source, os.path.join(album_dir, name))
            # mmm.jpg is listed first, but the line has no '='. It should be
            # ignored for ordering and sorted with the other unlisted picture.
            # A later full-list sort would put mmm.jpg between aaa.jpg and zzz.jpg.
            with open(os.path.join(album_dir, '.meta'), 'w', encoding='utf-8') as meta:
                meta.write('mmm.jpg\n')
                meta.write('aaa.jpg =\n')
                meta.write('zzz.jpg =\n')

            from Album import Album
            import wsgiref.simple_server
            handler = wsgiref.simple_server.ServerHandler(
                sys.stdin, sys.stdout, sys.stderr, os.environ
            )
            names = [pic.getFileName() for pic in Album(album_dir, handler.start_response).getPics()]
            self.assertEqual(names, ['aaa.jpg', 'zzz.jpg', 'mmm.jpg'])
        finally:
            import Setup
            cache_dir = os.path.join(Setup.pathToPicCache, os.path.basename(album_dir))
            shutil.rmtree(album_dir)
            shutil.rmtree(cache_dir, ignore_errors=True)

    def test_album_description_lines_do_not_set_picture_order_or_comments(self):
        source = os.path.abspath(os.path.join(
            os.pardir, 'test_album', 'girls', '3168492054_f3e460f2a5_z_d.jpg'
        ))
        album_dir = tempfile.mkdtemp(
            prefix='pix2_meta_order_',
            dir=os.path.abspath(os.path.join(os.pardir, 'test_album')),
        )
        try:
            for name in ('aaa.jpg', 'mmm.jpg', 'zzz.jpg'):
                shutil.copyfile(source, os.path.join(album_dir, name))
            # A description line can contain '=' and even a picture filename.
            # It should stay description text: mmm.jpg remains in the
            # alphabetical remainder, and its comment comes only from a
            # picture line outside the description block.
            with open(os.path.join(album_dir, '.meta'), 'w', encoding='utf-8') as meta:
                meta.write('<album description>\n')
                meta.write('mmm.jpg = this is description text, not a comment\n')
                meta.write('</album description>\n')
                meta.write('aaa.jpg = real comment\n')
                meta.write('zzz.jpg =\n')

            from Album import Album
            import wsgiref.simple_server
            handler = wsgiref.simple_server.ServerHandler(
                sys.stdin, sys.stdout, sys.stderr, os.environ
            )
            album = Album(album_dir, handler.start_response)
            pics = album.getPics()
            self.assertEqual(
                [pic.getFileName() for pic in pics],
                ['aaa.jpg', 'zzz.jpg', 'mmm.jpg'],
            )
            comments = dict((pic.getFileName(), pic.getComment()) for pic in pics)
            self.assertEqual(comments['aaa.jpg'], 'real comment')
            self.assertEqual(comments['mmm.jpg'], '')
            self.assertEqual(comments['zzz.jpg'], '')
            self.assertIn('mmm.jpg = this is description text, not a comment', album.getDescription())
        finally:
            import Setup
            cache_dir = os.path.join(Setup.pathToPicCache, os.path.basename(album_dir))
            shutil.rmtree(album_dir)
            shutil.rmtree(cache_dir, ignore_errors=True)

    def test_unclosed_description_block_keeps_later_lines_as_description(self):
        source = os.path.abspath(os.path.join(
            os.pardir, 'test_album', 'girls', '3168492054_f3e460f2a5_z_d.jpg'
        ))
        album_dir = tempfile.mkdtemp(
            prefix='pix2_meta_order_',
            dir=os.path.abspath(os.path.join(os.pardir, 'test_album')),
        )
        try:
            for name in ('aaa.jpg', 'mmm.jpg', 'zzz.jpg'):
                shutil.copyfile(source, os.path.join(album_dir, name))
            # With no closing tag, the rest of the file stays description text.
            # Those picture lines do not set order or comments.
            with open(os.path.join(album_dir, '.meta'), 'w', encoding='utf-8') as meta:
                meta.write('<album description>\n')
                meta.write('album text\n')
                meta.write('mmm.jpg = swallowed comment\n')
                meta.write('aaa.jpg = also swallowed\n')

            from Album import Album
            import wsgiref.simple_server
            handler = wsgiref.simple_server.ServerHandler(
                sys.stdin, sys.stdout, sys.stderr, os.environ
            )
            album = Album(album_dir, handler.start_response)
            pics = album.getPics()
            self.assertEqual(
                [pic.getFileName() for pic in pics],
                ['aaa.jpg', 'mmm.jpg', 'zzz.jpg'],
            )
            comments = dict((pic.getFileName(), pic.getComment()) for pic in pics)
            self.assertEqual(comments['aaa.jpg'], '')
            self.assertEqual(comments['mmm.jpg'], '')
            self.assertEqual(comments['zzz.jpg'], '')
            description = album.getDescription()
            self.assertIn('album text', description)
            self.assertIn('mmm.jpg = swallowed comment', description)
            self.assertIn('aaa.jpg = also swallowed', description)

            status, album_page = self._wsgi_request(
                'album=' + os.path.basename(album_dir)
            )
            self.assertTrue(status.startswith('200'), status)
            description_html = self._album_description_html(album_page)
            self.assertIn(b'album text', description_html)
            self.assertIn(b'mmm.jpg = swallowed comment', description_html)
            self.assertIn(b'aaa.jpg = also swallowed', description_html)
            comment_start = album_page.index(b'id="comment"')
            comment_end = album_page.index(b'id="album_desc"')
            self.assertNotIn(b'swallowed', album_page[comment_start:comment_end])
        finally:
            import Setup
            cache_dir = os.path.join(Setup.pathToPicCache, os.path.basename(album_dir))
            shutil.rmtree(album_dir)
            shutil.rmtree(cache_dir, ignore_errors=True)

    def test_picture_line_before_description_still_sets_order_and_comment(self):
        source = os.path.abspath(os.path.join(
            os.pardir, 'test_album', 'girls', '3168492054_f3e460f2a5_z_d.jpg'
        ))
        album_dir = tempfile.mkdtemp(
            prefix='pix2_meta_order_',
            dir=os.path.abspath(os.path.join(os.pardir, 'test_album')),
        )
        album_name = os.path.basename(album_dir)
        try:
            for name in ('aaa.jpg', 'mmm.jpg', 'zzz.jpg'):
                shutil.copyfile(source, os.path.join(album_dir, name))
            # A picture line above the description block should still set
            # order and the comment. The description block can appear later.
            with open(os.path.join(album_dir, '.meta'), 'w', encoding='utf-8') as meta:
                meta.write('zzz.jpg = before the description\n')
                meta.write('mmm.jpg = also before the description\n')
                meta.write('<album description>\n')
                meta.write('description after the picture lines\n')
                meta.write('aaa.jpg = this line stays description text\n')
                meta.write('</album description>\n')

            from Album import Album
            import wsgiref.simple_server
            handler = wsgiref.simple_server.ServerHandler(
                sys.stdin, sys.stdout, sys.stderr, os.environ
            )
            album = Album(album_dir, handler.start_response)
            pics = album.getPics()
            self.assertEqual(
                [pic.getFileName() for pic in pics],
                ['zzz.jpg', 'mmm.jpg', 'aaa.jpg'],
            )
            comments = dict((pic.getFileName(), pic.getComment()) for pic in pics)
            self.assertEqual(comments['zzz.jpg'], 'before the description')
            self.assertEqual(comments['mmm.jpg'], 'also before the description')
            self.assertEqual(comments['aaa.jpg'], '')
            self.assertIn(
                'description after the picture lines',
                album.getDescription(),
            )

            status, album_page = self._wsgi_request('album=' + album_name)
            self.assertTrue(status.startswith('200'), status)
            description_html = self._album_description_html(album_page)
            self.assertIn(b'description after the picture lines', description_html)
            self.assertIn(b'aaa.jpg = this line stays description text', description_html)

            status, picture_page = self._wsgi_request(
                'album=%s&pic=zzz.jpg' % album_name
            )
            self.assertTrue(status.startswith('200'), status)
            self.assertIn(b'before the description', picture_page)
        finally:
            import Setup
            cache_dir = os.path.join(Setup.pathToPicCache, album_name)
            shutil.rmtree(album_dir)
            shutil.rmtree(cache_dir, ignore_errors=True)

    def test_comment_keeps_text_after_a_second_equals_sign(self):
        source = os.path.abspath(os.path.join(
            os.pardir, 'test_album', 'girls', '3168492054_f3e460f2a5_z_d.jpg'
        ))
        album_dir = tempfile.mkdtemp(
            prefix='pix2_meta_order_',
            dir=os.path.abspath(os.path.join(os.pardir, 'test_album')),
        )
        album_name = os.path.basename(album_dir)
        try:
            shutil.copyfile(source, os.path.join(album_dir, 'aaa.jpg'))
            with open(os.path.join(album_dir, '.meta'), 'w', encoding='utf-8') as meta:
                meta.write('aaa.jpg = before = after\n')

            from Album import Album
            import wsgiref.simple_server
            handler = wsgiref.simple_server.ServerHandler(
                sys.stdin, sys.stdout, sys.stderr, os.environ
            )
            album = Album(album_dir, handler.start_response)
            self.assertEqual(album.getPics()[0].getComment(), 'before = after')

            status, picture_page = self._wsgi_request(
                'album=%s&pic=aaa.jpg' % album_name
            )
            self.assertTrue(status.startswith('200'), status)
            self.assertIn(b'before = after', picture_page)
        finally:
            import Setup
            cache_dir = os.path.join(Setup.pathToPicCache, album_name)
            shutil.rmtree(album_dir)
            shutil.rmtree(cache_dir, ignore_errors=True)

    def _wsgi_request(self, query):
        from Application import Application
        app = Application()
        captured = {}

        def start_response(status, headers):
            captured['status'] = status

        environ = {
            'PATH_INFO': '/',
            'QUERY_STRING': query,
            'REQUEST_METHOD': 'GET',
            'CONTENT_LENGTH': '0',
            'CONTENT_TYPE': '',
            'wsgi.input': BytesIO(b''),
        }
        result = app(environ, start_response)
        try:
            data = b''.join(result)
        finally:
            close = getattr(result, 'close', None)
            if close is not None:
                close()
        return captured.get('status', ''), data

    def test_comments_and_descriptions_are_escaped_in_html(self):
        source = os.path.abspath(os.path.join(
            os.pardir, 'test_album', 'girls', '3168492054_f3e460f2a5_z_d.jpg'
        ))
        album_dir = tempfile.mkdtemp(
            prefix='pix2_meta_order_',
            dir=os.path.abspath(os.path.join(os.pardir, 'test_album')),
        )
        album_name = os.path.basename(album_dir)
        try:
            shutil.copyfile(source, os.path.join(album_dir, 'aaa.jpg'))
            with open(os.path.join(album_dir, '.meta'), 'w', encoding='utf-8') as meta:
                meta.write('<album description>\n')
                meta.write('Tom & Jerry <b>show</b>\n')
                meta.write('</album description>\n')
                meta.write('aaa.jpg = 1 < 2 & "quoted"\n')

            status, album_page = self._wsgi_request('album=' + album_name)
            self.assertTrue(status.startswith('200'), status)
            self.assertIn(b'Tom &amp; Jerry &lt;b&gt;show&lt;/b&gt;', album_page)
            self.assertNotIn(b'<b>show</b>', album_page)

            status, picture_page = self._wsgi_request(
                'album=%s&pic=aaa.jpg' % album_name
            )
            self.assertTrue(status.startswith('200'), status)
            self.assertIn(b'1 &lt; 2 &amp; &quot;quoted&quot;', picture_page)
            self.assertNotIn(b'1 < 2 & "quoted"', picture_page)

            # An album page with no description shows the first picture comment.
            with open(os.path.join(album_dir, '.meta'), 'w', encoding='utf-8') as meta:
                meta.write('aaa.jpg = 1 < 2 & "quoted"\n')
            status, first_picture_page = self._wsgi_request('album=' + album_name)
            self.assertTrue(status.startswith('200'), status)
            self.assertIn(b'1 &lt; 2 &amp; &quot;quoted&quot;', first_picture_page)
            self.assertNotIn(b'1 < 2 & "quoted"', first_picture_page)
        finally:
            import Setup
            cache_dir = os.path.join(Setup.pathToPicCache, album_name)
            shutil.rmtree(album_dir)
            shutil.rmtree(cache_dir, ignore_errors=True)

    def _page_title(self, page):
        start = page.index(b'<title>') + len(b'<title>')
        end = page.index(b'</title>')
        return page[start:end]

    def _album_description_html(self, page):
        start = page.index(b'id="album_desc"')
        end = page.index(b'</div>', start)
        return page[start:end]

    def test_album_title_omits_the_picture_name_until_a_picture_is_selected(self):
        # An album request builds Pic(''), whose path is the working directory.
        # The title should follow the breadcrumb and name a picture only when
        # that request selected a recognized picture.
        status, album_page = self._wsgi_request('album=girls')
        self.assertTrue(status.startswith('200'), status)
        self.assertEqual(self._page_title(album_page), b'pix  &raquo; girls')
        self.assertIn(b'<a href="?album=girls">girls</a>', album_page)

        status, picture_page = self._wsgi_request(
            'album=girls&pic=IMG_20130512_103812.jpg'
        )
        self.assertTrue(status.startswith('200'), status)
        self.assertEqual(
            self._page_title(picture_page),
            b'pix  &raquo; girls &raquo; IMG_20130512_103812',
        )

        status, unrecognized_page = self._wsgi_request(
            'album=girls&pic=DSC01202.JPG'
        )
        self.assertTrue(status.startswith('200'), status)
        self.assertEqual(self._page_title(unrecognized_page), b'pix  &raquo; girls')
        self.assertNotIn(b'DSC01202', self._page_title(unrecognized_page))

        import Setup
        root_name = os.path.basename(os.path.normpath(Setup.albumLoc)).encode('ascii')
        status, root_page = self._wsgi_request('')
        self.assertTrue(status.startswith('200'), status)
        self.assertEqual(self._page_title(root_page), b'pix  &raquo; ' + root_name)


if __name__ == '__main__':
    unittest.main()
