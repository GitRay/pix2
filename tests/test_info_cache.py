import json
import os
import sys
import unittest

# make sure bin directory is in path
sys.path.append(os.path.join(os.pardir, 'bin'))


class TestInfoCache(unittest.TestCase):
    def _handler(self):
        import wsgiref.simple_server
        return wsgiref.simple_server.ServerHandler(
            sys.stdin, sys.stdout, sys.stderr, os.environ
        )

    def _pic_path(self):
        return os.path.abspath(os.path.join(
            os.pardir, 'test_album', 'boys', '1370366193_1ace76e049_b_d.jpg'
        ))

    def _remove_cache(self, pic_path):
        from Pic import Pic
        cache_path = Pic.getInfoCachePath(pic_path)
        if os.path.isfile(cache_path):
            os.remove(cache_path)

    def test_json_cache_round_trip(self):
        from Pic import Pic

        pic_path = self._pic_path()
        handler = self._handler()
        saved = Pic(handler.start_response, pic_path)
        cache_path = Pic.getInfoCachePath(pic_path)
        try:
            self.assertTrue(os.path.basename(cache_path).startswith('.json_'))
            with open(cache_path, encoding='utf-8') as cache_file:
                record = json.load(cache_file)
            self.assertEqual(sorted(record), ['picDim', 'picFormat', 'picOrientation'])
            self.assertNotIn('exists', record)
            self.assertNotIn('resizedDict', record)

            loaded = Pic.loadInfoCache(handler.start_response, pic_path)
            self.assertTrue(loaded.isPic)
            self.assertEqual(loaded.picPath, saved.picPath)
            self.assertEqual(loaded.picDim, saved.picDim)
            self.assertEqual(loaded.picFormat, saved.picFormat)
            self.assertEqual(loaded.picOrientation, saved.picOrientation)
            self.assertEqual(
                loaded.resizedDict['thumb']['path'],
                saved.resizedDict['thumb']['path'],
            )
        finally:
            self._remove_cache(pic_path)

    def test_loaded_cache_rechecks_empty_thumbnail(self):
        from Pic import Pic

        pic_path = self._pic_path()
        handler = self._handler()
        pic = Pic(handler.start_response, pic_path)
        thumb_path = pic.resizedDict['thumb']['path']
        cache_dir = os.path.dirname(thumb_path)
        if not os.path.isdir(cache_dir):
            os.makedirs(cache_dir)
        if os.path.isfile(thumb_path):
            os.remove(thumb_path)
        with open(thumb_path, 'wb'):
            pass
        try:
            loaded = Pic.loadInfoCache(handler.start_response, pic_path)
            self.assertEqual(os.path.getsize(thumb_path), 0)
            self.assertFalse(loaded.resizedDict['thumb']['exists'])
            self.assertIn('pict_creator=thumb', loaded.getResizedLink('thumb')[3])
        finally:
            if os.path.isfile(thumb_path):
                os.remove(thumb_path)
            self._remove_cache(pic_path)

    def test_album_listing_rechecks_empty_thumbnail(self):
        from Album import Album
        from Pic import Pic

        pic_path = self._pic_path()
        handler = self._handler()
        pic = Pic(handler.start_response, pic_path)
        thumb_path = pic.resizedDict['thumb']['path']
        if os.path.isfile(thumb_path):
            os.remove(thumb_path)
        pic_iterator = pic.spitOutResizedImage('thumb')
        next(pic_iterator)
        pic_iterator.close()
        self.assertTrue(os.path.getsize(thumb_path) > 0)
        with open(thumb_path, 'wb'):
            pass
        try:
            album = Album(os.path.dirname(pic_path), handler.start_response)
            match = [
                album_pic for album_pic in album.pics
                if album_pic.getFileName() == os.path.basename(pic_path)
            ][0]
            self.assertFalse(match.resizedDict['thumb']['exists'])
            self.assertIn('pict_creator=thumb', match.getResizedLink('thumb')[3])
        finally:
            if os.path.isfile(thumb_path):
                os.remove(thumb_path)
            self._remove_cache(pic_path)

    def test_invalid_cache_is_rejected(self):
        from Pic import Pic

        pic_path = self._pic_path()
        handler = self._handler()
        Pic(handler.start_response, pic_path)
        cache_path = Pic.getInfoCachePath(pic_path)
        try:
            with open(cache_path, 'w', encoding='utf-8') as cache_file:
                cache_file.write('{')
            with self.assertRaises(ValueError):
                Pic.loadInfoCache(handler.start_response, pic_path)

            with open(cache_path, 'w', encoding='utf-8') as cache_file:
                json.dump({'picDim': [10, 10]}, cache_file)
            with self.assertRaises(KeyError):
                Pic.loadInfoCache(handler.start_response, pic_path)
        finally:
            self._remove_cache(pic_path)

    def test_album_rebuilds_picture_after_invalid_cache(self):
        from Album import Album
        from Pic import Pic

        pic_path = self._pic_path()
        handler = self._handler()
        Pic(handler.start_response, pic_path)
        cache_path = Pic.getInfoCachePath(pic_path)
        try:
            with open(cache_path, 'w', encoding='utf-8') as cache_file:
                cache_file.write('not json')
            album = Album(os.path.dirname(pic_path), handler.start_response)
            match = [
                album_pic for album_pic in album.pics
                if album_pic.getFileName() == os.path.basename(pic_path)
            ][0]
            self.assertTrue(match.isPic)
            self.assertEqual(match.picFormat, 'JPEG')
            with open(cache_path, encoding='utf-8') as cache_file:
                record = json.load(cache_file)
            self.assertEqual(record['picFormat'], 'JPEG')
        finally:
            self._remove_cache(pic_path)


if __name__ == '__main__':
    unittest.main()
