import unittest
# make sure bin directory is in path
import sys, os
sys.path.append(os.path.join(os.pardir,'bin'))

class TestPicMethods(unittest.TestCase):
    def test_info_cache_path(self):
        # some cache paths were too long for the filesystem
        from Pic import Pic
        import Setup
        long_file_name = os.path.abspath(os.path.join(os.pardir,'test_album','other','Stella, on back - Q.A.C. Speech Day - June 14, 1975 L. to R. Two male teachers, Mrs. Elhhetih, Mrs. Lacey, Mde De Nehludoff, Y.T., Mrs. Bisade, Mrs. Abdullehi - principal - and Mrs. Abbe Kyari - wife of the then Governor of Keduna State.tif'))
        short_file_name = Pic.getInfoCachePath(long_file_name)
        self.assertTrue(len(short_file_name) < Setup.f_namemax)

    def test_Pic_object_info(self):
        # there was a problem using PIL to read ray_img882.tif
        from Pic import Pic
        # Pic object needs a "start_response" object. We'll fake it.
        import wsgiref.simple_server
        this_handler = wsgiref.simple_server.ServerHandler(sys.stdin,sys.stdout,sys.stderr, os.environ)
        pic_path = os.path.join(os.pardir,'test_album','boys','ray_img882.tif')
        # Try to convert picture and make sure it's a JPEG (JFIF in the header)
        this_Pic = Pic(this_handler.start_response, pic_path)
        pic_iterator = this_Pic.spitOutResizedImage('thumb')
        # FileWrapper yields 128 KiB blocks. JFIF is in the header, so the first block is more than enough.
        first_part_of_file = next(pic_iterator)
        pic_iterator.close()
        self.assertTrue(b'JFIF' in first_part_of_file)
        
    def test_wrong_mode_error(self):
        # this file was causing PIL to throw a wrong mode error
        from Pic import Pic
        # Pic object needs a "start_response" object. We'll fake it.
        import wsgiref.simple_server
        this_handler = wsgiref.simple_server.ServerHandler(sys.stdin,sys.stdout,sys.stderr, os.environ)
        pic_path = os.path.join(os.pardir,'test_album','girls','ray_img904.tif')
        # Try to convert picture and make sure it's a JPEG (JFIF in the header)
        this_Pic = Pic(this_handler.start_response, pic_path)
        pic_iterator = this_Pic.spitOutResizedImage('thumb')
        # FileWrapper yields 128 KiB blocks. JFIF is in the header, so the first block is more than enough.
        first_part_of_file = next(pic_iterator)
        pic_iterator.close()
        self.assertTrue(b'JFIF' in first_part_of_file)
        
    def test_div_zero_error(self):
        # this file was causing PIL to throw ZeroDivisionError
        from Pic import Pic
        # Pic object needs a "start_response" object. We'll fake it.
        import wsgiref.simple_server
        this_handler = wsgiref.simple_server.ServerHandler(sys.stdin,sys.stdout,sys.stderr, os.environ)
        pic_path = os.path.join(os.pardir,'test_album','girls','IMG_20130512_103812.jpg')
        # Try to convert picture and make sure it's a JPEG (JFIF in the header)
        this_Pic = Pic(this_handler.start_response, pic_path)
        pic_iterator = this_Pic.spitOutResizedImage('thumb')
        # FileWrapper yields 128 KiB blocks. JFIF is in the header, so the first block is more than enough.
        first_part_of_file = next(pic_iterator)
        pic_iterator.close()
        self.assertTrue(b'JFIF' in first_part_of_file)
        
    def test_value_error(self):
        # this file was causing PIL to throw a ValueError
        from Pic import Pic
        # Pic object needs a "start_response" object. We'll fake it.
        import wsgiref.simple_server
        this_handler = wsgiref.simple_server.ServerHandler(sys.stdin,sys.stdout,sys.stderr, os.environ)
        pic_path = os.path.join(os.pardir,'test_album','other','DSC00101.JPG')
        # Try to convert picture and make sure it's a JPEG (JFIF in the header)
        this_Pic = Pic(this_handler.start_response, pic_path)
        pic_iterator = this_Pic.spitOutResizedImage('thumb')
        # FileWrapper yields 128 KiB blocks. JFIF is in the header, so the first block is more than enough.
        first_part_of_file = next(pic_iterator)
        pic_iterator.close()
        self.assertTrue(b'JFIF' in first_part_of_file)

    def test_filenotfound_error(self):
        # this file was causing pix2 to throw a FileNotFoundError
        from Pic import Pic
        # Pic object needs a "start_response" object. We'll fake it.
        import wsgiref.simple_server
        this_handler = wsgiref.simple_server.ServerHandler(sys.stdin,sys.stdout,sys.stderr, os.environ)
        pic_path = os.path.join(os.pardir,'test_album','other','ice_is_food.psd')
        # Try to convert picture and make sure it's a JPEG (JFIF in the header)
        this_Pic = Pic(this_handler.start_response, pic_path)
        pic_iterator = this_Pic.spitOutResizedImage('thumb')
        # FileWrapper yields 128 KiB blocks. JFIF is in the header, so the first block is more than enough.
        first_part_of_file = next(pic_iterator)
        pic_iterator.close()
        self.assertTrue(b'JFIF' in first_part_of_file)

    def test_os_error(self):
        # this file was causing pix2 to throw a OSError
        from Pic import Pic
        # Pic object needs a "start_response" object. We'll fake it.
        import wsgiref.simple_server
        this_handler = wsgiref.simple_server.ServerHandler(sys.stdin,sys.stdout,sys.stderr, os.environ)
        pic_path = os.path.join(os.pardir,'test_album','other','Stella, on back - Q.A.C. Speech Day - June 14, 1975 L. to R. Two male teachers, Mrs. Elhhetih, Mrs. Lacey, Mde De Nehludoff, Y.T., Mrs. Bisade, Mrs. Abdullehi - principal - and Mrs. Abbe Kyari - wife of the then Governor of Keduna State.tif')
        # Try to convert picture and make sure it's a JPEG (JFIF in the header)
        this_Pic = Pic(this_handler.start_response, pic_path)
        pic_iterator = this_Pic.spitOutResizedImage('thumb')
        # FileWrapper yields 128 KiB blocks. JFIF is in the header, so the first block is more than enough.
        first_part_of_file = next(pic_iterator)
        pic_iterator.close()
        self.assertTrue(b'JFIF' in first_part_of_file)
    
    @unittest.skip('maybe not really a bug')
    def test_mac_aliases(self):
        # Mac aliases cause problems. Designed behavior is to detect the problem
        # and ignore the alias, not attempt to recognize aliases.
        from Pic import Pic
        # Pic object needs a "start_response" object. We'll fake it.
        import wsgiref.simple_server
        this_handler = wsgiref.simple_server.ServerHandler(sys.stdin,sys.stdout,sys.stderr, os.environ)
        pic_path = os.path.join(os.pardir,'test_album','girls','DSC01202.JPG')
        # Try to convert picture and make sure it's a JPEG (JFIF in the header)
        this_Pic = Pic(this_handler.start_response, pic_path)
        pic_iterator = this_Pic.spitOutResizedImage('thumb')
        # FileWrapper yields 128 KiB blocks. JFIF is in the header, so the first block is more than enough.
        first_part_of_file = next(pic_iterator)
        pic_iterator.close()
        #self.assertTrue(b'JFIF' in first_part_of_file)
    

    def test_empty_cache_file_is_not_reused(self):
        # A failed thumbnail write can leave a zero-byte cache file.
        # pix2 should generate that thumbnail again instead of linking to it.
        from Pic import Pic
        import wsgiref.simple_server
        this_handler = wsgiref.simple_server.ServerHandler(sys.stdin,sys.stdout,sys.stderr, os.environ)
        pic_path = os.path.abspath(os.path.join(os.pardir,'test_album','girls','IMG_20130512_103812.jpg'))
        this_Pic = Pic(this_handler.start_response, pic_path)
        thumb_path = this_Pic.resizedDict['thumb']['path']
        cache_dir = os.path.dirname(thumb_path)
        if not os.path.isdir(cache_dir):
            os.makedirs(cache_dir)
        if os.path.isfile(thumb_path):
            os.remove(thumb_path)
        with open(thumb_path, 'wb'):
            pass
        try:
            this_Pic.updateResizedImages()
            self.assertEqual(os.path.getsize(thumb_path), 0)
            self.assertFalse(this_Pic.resizedDict['thumb']['exists'])
            thumb_link = this_Pic.getResizedLink('thumb')[3]
            self.assertTrue('pict_creator=thumb' in thumb_link)

            regen_handler = wsgiref.simple_server.ServerHandler(sys.stdin,sys.stdout,sys.stderr, os.environ)
            this_Pic.start_response = regen_handler.start_response
            pic_iterator = this_Pic.spitOutResizedImage('thumb')
            # FileWrapper yields 128 KiB blocks. JFIF is in the header, so the first block is more than enough.
            first_part_of_file = next(pic_iterator)
            pic_iterator.close()
            self.assertTrue(b'JFIF' in first_part_of_file)
            self.assertTrue(os.path.getsize(thumb_path) > 0)
            this_Pic.updateResizedImages()
            self.assertTrue(this_Pic.resizedDict['thumb']['exists'])
        finally:
            if os.path.isfile(thumb_path):
                os.remove(thumb_path)

    def test_failed_imagemagick_resize_discards_partial_file(self):
        # convert can fail after writing a partial thumbnail. That file must
        # not be kept, or the next album view will treat it as finished.
        from Pic import Pic
        import Setup
        import stat
        import tempfile
        import wsgiref.simple_server

        pic_path = os.path.abspath(os.path.join(os.pardir,'test_album','girls','IMG_20130512_103812.jpg'))
        this_handler = wsgiref.simple_server.ServerHandler(sys.stdin,sys.stdout,sys.stderr, os.environ)
        this_Pic = Pic(this_handler.start_response, pic_path)
        thumb_path = this_Pic.resizedDict['thumb']['path']
        cache_dir = os.path.dirname(thumb_path)
        if not os.path.isdir(cache_dir):
            os.makedirs(cache_dir)
        if os.path.isfile(thumb_path):
            os.remove(thumb_path)

        script = tempfile.NamedTemporaryFile('w', prefix='pix2-fail-convert-', delete=False)
        script.write('#!%s\nimport sys\nopen(sys.argv[-1], "wb").write(b"partial")\nsys.exit(1)\n' % sys.executable)
        script.close()
        os.chmod(script.name, os.stat(script.name).st_mode | stat.S_IEXEC)
        original_convert = Setup.pathToConvert
        try:
            Setup.pathToConvert = script.name
            with self.assertRaises(Exception) as raised:
                this_Pic.resizeWithIM(this_Pic.resizedDict['thumb'])
            self.assertEqual(raised.exception.__class__.__name__, 'CalledProcessError')
            self.assertFalse(os.path.isfile(thumb_path))
            this_Pic.updateResizedImages()
            self.assertFalse(this_Pic.resizedDict['thumb']['exists'])
        finally:
            Setup.pathToConvert = original_convert
            os.remove(script.name)
            if os.path.isfile(thumb_path):
                os.remove(thumb_path)

    def test_missing_or_directory_cache_path_is_not_reused(self):
        # A missing cache file, or a directory sitting on that path, should
        # send the album back to the thumbnail generator.
        from Pic import Pic
        import wsgiref.simple_server
        this_handler = wsgiref.simple_server.ServerHandler(sys.stdin,sys.stdout,sys.stderr, os.environ)
        pic_path = os.path.abspath(os.path.join(os.pardir,'test_album','girls','IMG_20130512_103812.jpg'))
        this_Pic = Pic(this_handler.start_response, pic_path)
        thumb_path = this_Pic.resizedDict['thumb']['path']
        cache_dir = os.path.dirname(thumb_path)
        if not os.path.isdir(cache_dir):
            os.makedirs(cache_dir)
        if os.path.isfile(thumb_path):
            os.remove(thumb_path)
        elif os.path.isdir(thumb_path):
            os.rmdir(thumb_path)
        try:
            this_Pic.updateResizedImages()
            self.assertFalse(this_Pic.resizedDict['thumb']['exists'])
            os.mkdir(thumb_path)
            this_Pic.updateResizedImages()
            self.assertFalse(this_Pic.resizedDict['thumb']['exists'])
            self.assertTrue('pict_creator=thumb' in this_Pic.getResizedLink('thumb')[3])
        finally:
            if os.path.isdir(thumb_path):
                os.rmdir(thumb_path)
            elif os.path.isfile(thumb_path):
                os.remove(thumb_path)

    def test_whole_directory(self):
        # in addition to testing individual troublesome files, go through every file in the album
        import Setup
        from Album import Album
        # Album object needs a "start_response" object. We'll fake it.
        import wsgiref.simple_server
        this_handler = wsgiref.simple_server.ServerHandler(sys.stdin,sys.stdout,sys.stderr, os.environ)
        # recursively import all albums (OK, I guess it will only go 10000 directories deep...)
        album = Album(Setup.albumLoc,this_handler.start_response,recurse=10000)
        
        
if __name__ == '__main__':
    unittest.main()