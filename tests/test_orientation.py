import os
import shutil
import sys
import tempfile
import unittest

# make sure bin directory is in path
sys.path.append(os.path.join(os.pardir, 'bin'))

FIXTURE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures', 'exif-orientation')

# Stored size is the pixel size in the file. Display size is the size after
# pix2 applies the orientation. Thumb size follows the 80x60 thumbnail box.
ORIENTATION_CASES = (
    # name, orientation, display size, thumb size
    ('Landscape_1.jpg', 1, (1800, 1200), (80, 53)),
    ('Landscape_3.jpg', 3, (1800, 1200), (80, 53)),
    ('Landscape_6.jpg', 6, (1800, 1200), (80, 53)),
    ('Landscape_8.jpg', 8, (1800, 1200), (80, 53)),
    ('Portrait_6.jpg', 6, (1200, 1800), (40, 60)),
)


def _mean_channel_difference(left, right):
    from PIL import ImageChops, ImageStat
    difference = ImageChops.difference(left.convert('RGB'), right.convert('RGB'))
    means = ImageStat.Stat(difference).mean
    return sum(means) / float(len(means))


def _resample_filter():
    from PIL import Image
    if hasattr(Image, 'Resampling'):
        return Image.Resampling.LANCZOS
    if hasattr(Image, 'LANCZOS'):
        return Image.LANCZOS
    return Image.ANTIALIAS


def _transpose_method(name):
    from PIL import Image
    if hasattr(Image, 'Transpose'):
        return getattr(Image.Transpose, name)
    return getattr(Image, name)


class TestExifOrientation(unittest.TestCase):
    def _album_root(self):
        return os.path.abspath(os.path.join(os.pardir, 'test_album'))

    def _remove_generated_files(self, pic_path, thumb_path):
        Pic = self._pic_module().Pic
        if thumb_path and os.path.isfile(thumb_path):
            os.remove(thumb_path)
        pickle_path = Pic.getPicklePath(pic_path)
        if os.path.isfile(pickle_path):
            os.remove(pickle_path)
        cache_dir = os.path.dirname(thumb_path) if thumb_path else ''
        if cache_dir and os.path.isdir(cache_dir) and not os.listdir(cache_dir):
            os.rmdir(cache_dir)

    def _pic_module(self):
        # Pic imports Pillow only when Setup.USE_PIL is true at import time.
        # Reload it after a test switches that flag.
        import importlib
        import Pic
        return importlib.reload(Pic)

    def _assert_orientation_case(self, fixture_name, orientation, display_size, thumb_size):
        Pic = self._pic_module().Pic
        from PIL import Image, ImageOps
        import wsgiref.simple_server

        fixture_path = os.path.join(FIXTURE_DIR, fixture_name)
        self.assertTrue(os.path.isfile(fixture_path), fixture_path)
        with Image.open(fixture_path) as source:
            self.assertEqual(source.getexif().get(274), orientation)

        album_root = self._album_root()
        work_dir = tempfile.mkdtemp(prefix='exif-orient-', dir=album_root)
        pic_path = os.path.join(work_dir, fixture_name)
        thumb_path = ''
        try:
            shutil.copyfile(fixture_path, pic_path)
            handler = wsgiref.simple_server.ServerHandler(
                sys.stdin, sys.stdout, sys.stderr, os.environ
            )
            pic = Pic(handler.start_response, pic_path)
            self.assertTrue(pic.isPic)
            self.assertEqual(pic.picOrientation, orientation)
            self.assertEqual(tuple(pic.picDim), display_size)

            thumb_path = pic.resizedDict['thumb']['path']
            if os.path.isfile(thumb_path):
                os.remove(thumb_path)
            pic_iterator = pic.spitOutResizedImage('thumb')
            # Thumbnails are only a few kilobytes, well under the first 128 KiB block.
            jpeg_bytes = next(pic_iterator)
            pic_iterator.close()
            self.assertTrue(jpeg_bytes.startswith(b'\xff\xd8'))
            self.assertTrue(os.path.isfile(thumb_path), thumb_path)

            with Image.open(thumb_path) as thumb:
                thumb_image = thumb.convert('RGB')
                thumb_orientation = thumb.getexif().get(274, 1)
            self.assertEqual(thumb_image.size, thumb_size)
            # A leftover orientation tag would make a viewer rotate the thumbnail again.
            self.assertIn(thumb_orientation, (0, 1))

            with Image.open(fixture_path) as source:
                expected = ImageOps.exif_transpose(source).convert('RGB')
            expected = expected.resize(thumb_size, _resample_filter())
            matched = _mean_channel_difference(thumb_image, expected)
            upside_down = _mean_channel_difference(
                thumb_image, expected.transpose(_transpose_method('ROTATE_180'))
            )
            # JPEG resize noise stays small. The wrong turn is far from the upright photo.
            self.assertLess(matched, 15, '%s mean difference %.2f' % (fixture_name, matched))
            self.assertGreater(upside_down, matched + 20)
            if orientation in (6, 8):
                quarter_turn = _mean_channel_difference(
                    thumb_image,
                    expected.transpose(_transpose_method('ROTATE_90')).resize(thumb_size),
                )
                self.assertGreater(quarter_turn, matched + 20)
        finally:
            self._remove_generated_files(pic_path, thumb_path)
            shutil.rmtree(work_dir, ignore_errors=True)

    def test_pillow_orientation_thumbnails(self):
        import Setup
        original_use_pil = Setup.USE_PIL
        Setup.USE_PIL = True
        try:
            for case in ORIENTATION_CASES:
                with self.subTest(fixture=case[0]):
                    self._assert_orientation_case(*case)
        finally:
            Setup.USE_PIL = original_use_pil

    def test_imagemagick_orientation_thumbnails(self):
        import Setup
        if not os.path.isfile(Setup.pathToConvert) or not os.path.isfile(Setup.pathToIdentify):
            self.skipTest('ImageMagick identify and convert are not installed')
        original_use_pil = Setup.USE_PIL
        Setup.USE_PIL = False
        try:
            for case in ORIENTATION_CASES:
                with self.subTest(fixture=case[0]):
                    self._assert_orientation_case(*case)
        finally:
            Setup.USE_PIL = original_use_pil


if __name__ == '__main__':
    unittest.main()
