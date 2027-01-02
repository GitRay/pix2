import os
import sys
import unittest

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


if __name__ == '__main__':
    unittest.main()
