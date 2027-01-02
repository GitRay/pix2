#!/usr/bin/env python3

import sys, os, string, subprocess, shutil, posixpath, errno, copy, wsgiref.util, posixpath, warnings, hashlib, json, stat
from urllib.parse import quote_plus, quote, urlencode
from html import escape

import Setup

if (Setup.USE_PIL):
  try:
    from PIL import Image
  except ImportError:
    print("You specify PIL in Setup.py, but you do not have PIL installed.\nGet PIL at http://www.pythonware.com/products/pil",file=sys.stderr)
    Setup.USE_PIL = False


# image_formats stores filename extensions. Pillow and ImageMagick report
# format names, and a few of those names differ from the usual extensions.
_FORMAT_EXTENSION_ALIASES = {
  'JPEG': ('JPG', 'JPEG', 'JPE', 'JFIF'),
  'JPG': ('JPG', 'JPEG', 'JPE', 'JFIF'),
  'TIFF': ('TIF', 'TIFF'),
  'TIF': ('TIF', 'TIFF'),
  'PICT': ('PICT', 'PCT'),
  'PCT': ('PICT', 'PCT'),
}


def _names_for_format(image_format):
  fmt = image_format.upper()
  names = set(_FORMAT_EXTENSION_ALIASES.get(fmt, (fmt,)))
  names.add(fmt)
  if Setup.USE_PIL and hasattr(Image, 'registered_extensions'):
    Image.init()
    for extension, registered_format in Image.registered_extensions().items():
      if registered_format.upper() == fmt:
        names.add(extension.upper().lstrip('.'))
  return names


def _allowed_name_for_format(image_format):
  # Return the image_formats entry that accepts this detected format, or None.
  if not image_format:
    return None
  names = _names_for_format(image_format)
  matches = []
  for allowed in Setup.image_formats:
    if allowed.upper() in names:
      matches.append(allowed.upper())
  if not matches:
    return None
  # Later code sends PSD files to ImageMagick, so keep that name when it matches.
  if 'PSD' in matches:
    return 'PSD'
  return matches[0]


def _identify_format_with_pil(pic_path):
  # Image.open() reads the header only. Pixel data stays unloaded, so a large
  # non-image file is rejected without decoding it.
  if not Setup.USE_PIL:
    return None
  image_file = None
  image = None
  old_stderr = sys.stderr
  try:
    image_file = open(pic_path, 'rb')
    with open(os.devnull, 'w') as devnull:
      sys.stderr = devnull
      try:
        image = Image.open(image_file)
        return image.format
      finally:
        sys.stderr = old_stderr
  except Exception:
    return None
  finally:
    if image is not None:
      image.close()
    if image_file is not None:
      image_file.close()


def _identify_format_with_im(pic_path):
  # -ping reads metadata only. [0] keeps ImageMagick on the first frame if the
  # file turns out to be a video, instead of unpacking the whole sequence.
  identify_path = getattr(Setup, 'pathToIdentify', '')
  if not identify_path or not os.path.isfile(identify_path):
    return None
  try:
    with open(os.devnull, 'w') as dev_null:
      text = subprocess.check_output(
        [identify_path, '-ping', '-format', '%m', pic_path + '[0]'],
        stderr=dev_null,
      )
  except (subprocess.CalledProcessError, OSError):
    return None
  image_format = text.decode().strip()
  if image_format == '':
    return None
  return image_format.split()[0]


def identify_image_format(pic_path):
  # Used only for files with no extension. Prefer Pillow, and ask ImageMagick
  # only when Pillow cannot recognize the file.
  image_format = _identify_format_with_pil(pic_path)
  if image_format:
    return image_format
  return _identify_format_with_im(pic_path)


def _resample_filter():
  if hasattr(Image, 'Resampling'):
    return Image.Resampling.LANCZOS
  if hasattr(Image, 'LANCZOS'):
    return Image.LANCZOS
  return Image.ANTIALIAS


def _transpose_method(name):
  if hasattr(Image, 'Transpose'):
    return getattr(Image.Transpose, name)
  return getattr(Image, name)


def _scale_to_8bit(image):
  # Pillow clips values above 255 when converting to L or RGB, which washes
  # out 16-bit images. ImageMagick maps the full 16-bit range 0..65535 onto
  # 0..255 and leaves the stored exposure unchanged. Use that same fixed scale
  # so the Pillow path and the ImageMagick fallback keep the same brightness.
  if image.mode in ('I;16', 'I;16B', 'I;16L', 'I;16N', 'I'):
    image_i = image.convert('I')
    max_val = image_i.getextrema()[1]
    if image.mode == 'I' and max_val <= 255:
      return image_i.convert('L')
    if max_val > 65535:
      # Rare 32-bit samples: scale from the brightest value so they stay visible.
      scale = 255.0 / float(max_val)
    else:
      scale = 255.0 / 65535.0
    return image_i.point(lambda value: value * scale).convert('L')
  return image


def _exif_orientation(image):
  # Pillow 10 deprecated the private _getexif() method; Pillow 13 removed it.
  # Orientation lives in IFD0, so the public getexif() mapping is enough.
  try:
    warnings.simplefilter("ignore")
    if hasattr(image, 'getexif'):
      exif_data = image.getexif()
    elif hasattr(image, '_getexif'):
      exif_data = image._getexif()
    else:
      exif_data = None
    warnings.resetwarnings()
  except (AttributeError, IOError, ZeroDivisionError, ValueError, IndexError):
    return 1
  if not exif_data:
    return 1
  try:
    # I got the number for the EXIF "Orientation" field (274) from PIL.ExifTags.TAGS
    return exif_data.get(274, 1)
  except AttributeError:
    return 1


class Pic:

  def __init__(self, start_response,aPicPath = ''):
    self.start_response = start_response
    self.isPic = False
    self.picPath = os.path.normpath(os.path.abspath(aPicPath))
    self.picDim = [0,0]      # width, height
    self.picFormat = ''
    self.picOrientation = 1
    self.resizedDict = { \
      'thumb': { \
        'exists': False, \
        'path': '', \
        'width': 80, \
        'height': 60 \
      }, \
      'web': { \
        'exists': False, \
        'path': '', \
        'width': 500, \
        'height': 400 \
      } \
    }
    
    # if the aPicPath is filled in, just look up the dimensions and some EXIF info
    if aPicPath != '':
      self.updatePicInfo()
      if self.isPic:
        # update the thumbnail paths
        self.updateResizedImages()
        # save the image metadata so we don't have to open the file again
        self.saveInfoCache()
    else:
      self.isPic = False
  
  @staticmethod
  def getInfoCachePath(pic_path):
    pic_relpic = os.path.relpath(pic_path, Setup.albumLoc)
    pic_cache = os.path.join(Setup.pathToPicCache, pic_relpic)
    [head, tail] = os.path.split(pic_cache)
    cache_suffix = '_' + str(os.path.getmtime(pic_path)) + "_" + str(os.path.getsize(pic_path))
    cache_path = os.path.join( \
      head, \
      '.json_' + tail + cache_suffix \
    )
    if len(cache_path) > Setup.f_namemax:
      cache_path = os.path.join( head, '.json_{}_{}'.format(Pic.getShortenedName(tail),cache_suffix))
    return os.path.normpath(cache_path)

  
  @staticmethod
  def getShortenedName(orig_name):
    # sometimes the cached or resized names are too big for the filesystem
    # We'll try to make a unique name by using two different hashes tacked together
    # Stitch together SHA1 and MD5, since those are short-ish hashes gauranteed
    # to be available in hashlib
    b_fname = orig_name.encode()
    sha_text = hashlib.sha1(b_fname).hexdigest()
    md5_text = hashlib.md5(b_fname).hexdigest()
    return sha_text + '_' + md5_text
    
    
  def saveInfoCache(self):
    # Thumbnail existence is left out on purpose. The cache file can appear,
    # disappear, or be left empty after this record is written.
    cache_path = self.getInfoCachePath(self.picPath)
    [head, tail] = os.path.split(cache_path)
    try:
      os.makedirs(head)
    except OSError as exception:
      if exception.errno != errno.EEXIST:
        raise
    record = {
      'picDim': [int(self.picDim[0]), int(self.picDim[1])],
      'picFormat': self.picFormat,
      'picOrientation': int(self.picOrientation),
    }
    with open(cache_path, 'w', encoding='utf-8') as cache_file:
      json.dump(record, cache_file)


  @staticmethod
  def loadInfoCache(start_response, pic_path):
    cache_path = Pic.getInfoCachePath(pic_path)
    with open(cache_path, encoding='utf-8') as cache_file:
      record = json.load(cache_file)
    pic_dim = record['picDim']
    pic_format = record['picFormat']
    pic_orientation = record['picOrientation']
    if (
      not isinstance(pic_dim, list)
      or len(pic_dim) != 2
      or isinstance(pic_dim[0], bool)
      or isinstance(pic_dim[1], bool)
      or not isinstance(pic_dim[0], int)
      or not isinstance(pic_dim[1], int)
      or pic_dim[0] <= 0
      or pic_dim[1] <= 0
      or not isinstance(pic_format, str)
      or pic_format == ''
      or isinstance(pic_orientation, bool)
      or not isinstance(pic_orientation, int)
    ):
      raise ValueError('invalid picture cache')
    loaded = Pic(start_response, '')
    loaded.picPath = os.path.normpath(os.path.abspath(pic_path))
    loaded.picDim = [pic_dim[0], pic_dim[1]]
    loaded.picFormat = pic_format
    loaded.picOrientation = pic_orientation
    loaded.isPic = True
    # Recompute thumbnail paths and whether each cache file is present.
    loaded.updateResizedImages()
    return loaded


  def getResizedLink(self,this_name):
    # return a path to either an existing thumbnail or to the script that makes thumbs
    # path relative to pics directory
    pic_path = self.resizedDict[this_name]['path']
    pic_relpic = os.path.normpath(os.path.relpath(self.picPath,Setup.albumLoc))
    # make it url-friendly
    
    pic_relpic_safe = self.makePathUrlFriendly(pic_relpic)
    # picture name
    [head, pic_fname] = os.path.split(self.picPath)
    pic_name_safe = self.getName()
    pic_fname_safe = self.makePathUrlFriendly(pic_fname, use_quote_plus=True)
    pic_width = self.resizedDict[this_name]['width']
    pic_height = self.resizedDict[this_name]['height']
    if self.resizedDict[this_name]['exists']:
      # path relative to the web server
      pic_relweb = os.path.relpath(pic_path,Setup.pathToPicCache)
      pic_relweb = os.path.normpath(os.path.join(Setup.webPathToPicCache,pic_relweb))
      # un-windows the path and make it safe for the web
      pic_relweb_safe = self.makePathUrlFriendly(self.webifyPath(pic_relweb))
    else:
      # path to the picture making script
      script_path = os.path.join(Setup.pathToCGI,'index.cgi')
      script_relweb = os.path.normpath(os.path.relpath(script_path,Setup.pathToCGI))
      script_relweb_safe = self.makePathUrlFriendly(self.webifyPath(script_relweb),use_quote_plus=True)
      pict_args = { 'pict_creator': this_name, 'pict_path': pic_relpic }
      pic_relweb_safe = script_relweb_safe + "?" + urlencode(pict_args)
      
    # Return web-friendly information about the photo
    return pic_fname_safe, pic_relpic_safe, pic_name_safe, pic_relweb_safe, pic_width, pic_height
  
  def webifyPath(self,path):
    # Windows likes backslashes. The web does not.
    abs_path = ''
    if os.path.isabs(path):
      abs_path = os.sep
      path = path[1:]
    remaining_path = path
    split_path = []
    while remaining_path != '':
      [head,tail] = os.path.split(remaining_path)
      remaining_path = head
      split_path = [tail] + split_path
    split_path = [abs_path] + split_path
    return posixpath.join(*split_path)

  def getPicDimsWithPIL(self):
    with open(self.picPath,'rb') as f:
      # PIL uses logger to throw crap onto stderr. We'll redirect it for now
      old_stderr = sys.stderr
      with open(os.devnull,'w') as devnull:
        sys.stderr = devnull
        try:
          this_image = Image.open(f)
        except:
          sys.stderr = old_stderr
          raise
      sys.stderr = old_stderr
      [self.picDim[0], self.picDim[1]] = this_image.size
      self.picFormat = this_image.format
      # get the rotation
      self.picOrientation = _exif_orientation(this_image)
  

  def getPicDimsWithIM(self):
    # add "[0]" to picture path so that imagemagick only looks at the first frame of the file,
    # just in case it is a big video
    this_path = self.picPath + '[0]'
    # swallow any subprocess stderr output by redirecting to dev/null
    with open(os.devnull, 'w') as dev_null:
      text = subprocess.check_output( \
        [Setup.pathToIdentify, '-format', '%w %h %m %[exif:orientation]', this_path],\
        stderr=dev_null \
      )
    picDim = text.split()
    self.picDim[0] = int(picDim[0])
    self.picDim[1] = int(picDim[1])
    self.picFormat = picDim[2].decode()
    if len(picDim) > 3:
      self.picOrientation = int(picDim[3])
    else:
      self.picOrientation = 1

    
  def updatePicInfo(self):
    self.isPic = False
    tail = os.path.splitext(self.picPath)[1][1:].strip().upper()
    if tail == '':
      # file has no extension - see if we can still figure it out
      # Needed to do this because many of my old pictures came from Mac, which
      # formerly did not make much use of extensions.
      this_type = identify_image_format(self.picPath)
      allowed_name = _allowed_name_for_format(this_type)
      if allowed_name is not None:
        tail = allowed_name
      elif this_type:
        tail = this_type.upper()
      print('Missing extension, guess: {} in {}'.format(tail, self.picPath), file=sys.stderr)
    if not tail in Setup.image_formats:
      print('Not supported extension: {} in {}'.format(tail,self.picPath),file=sys.stderr)
      return
    # PIL is usually faster, but not for PhotoShop files.
    if Setup.USE_PIL and not tail == 'PSD':
      # Look up the picture dimensions.
      try:
        self.getPicDimsWithPIL()
      except IOError:
        # PIL can't deal with this file type
        # retry with imagemagick
        try:
          self.getPicDimsWithIM()
        except subprocess.CalledProcessError:
          # imagemagic can't do it
          self.isPic = False
          return
    else:
      # fall back on imagemagick
      try:
        self.getPicDimsWithIM()
      except subprocess.CalledProcessError:
        # imagemagic can't do it
        self.isPic = False
        return      
    if self.picOrientation == 6 or self.picOrientation == 8:
      # Rotation 270 (6) or Rotation 90 (8)
      # swap width and height
      [self.picDim[1],self.picDim[0]] = self.picDim
    
    self.isPic = True
    
    
  def getComment(self):
    if self.getOriginal() == '':
      return ''

    pathAndName = self.getOriginal()
    #nameBegin = string.rfind(pathAndName, os.sep)
    #dir = pathAndName[:nameBegin]
    [dir, fileName] = os.path.split(pathAndName)

    try:
      # This is the pix-style meta file
      metaFile = open('%s%s.meta' % (dir, os.sep), encoding='utf-8')
      meta_separator = '='
    except:
      try:
        # This is the yappa-style meta file 
        metaFile = open(os.path.join(dir,'captions.txt'), encoding='utf-8')
        meta_separator = '|'
      except:
        return ''

    #fileName = pathAndName[nameBegin + 1:]

    with metaFile:
      inDescription = False
      for metaLine in metaFile:
        if meta_separator == '=':
          if metaLine.find('<album description>') == 0:
            inDescription = True
            continue
          elif metaLine.find('</album description>') == 0:
            inDescription = False
            continue
          if inDescription:
            continue
        if meta_separator in metaLine:
        #if string.find(metaLine, meta_separator) != -1:
          splitMetaLine = metaLine.split(meta_separator)
          #splitMetaLine = string.split(metaLine, meta_separator)
          imageName = splitMetaLine[0].strip()
          #imageName = string.strip(splitMetaLine[0])
          if (imageName == fileName):
            return splitMetaLine[1].strip()
            #return string.strip(splitMetaLine[1])
      return ''

  def resizeCalcs(self, max_width, max_height, orig_width, orig_height):
     # Calculate the dimensions.
    ratio = 1.0*orig_width/orig_height
    new_width = orig_width
    new_height = orig_height
    if orig_width > max_width:
      #width is larger than height
      new_width = max_width
      new_height = int(round(max_width / ratio,0))
    if new_height > max_height:
      new_width = int(round(max_height * ratio,0))
      new_height = max_height
    return [new_width, new_height]
   
  def updateResizedImages(self):
    for this_resize in self.resizedDict:
      this_image = self.resizedDict[this_resize]
      [this_image['width'], this_image['height']] = \
        self.resizeCalcs(this_image['width'],this_image['height'],*self.picDim)
      [pic_path, pic_name] = os.path.split(self.picPath)
      [head,tail] = os.path.splitext(pic_name)
      path_pre = '%sx%s' % (this_image['width'], this_image['height'])
      this_image['path'] =  os.path.normpath(os.path.join( \
        Setup.pathToPicCache, \
        os.path.relpath(pic_path,Setup.albumLoc), \
        '{}.{}.jpg'.format(path_pre,head) \
      ))
      if len(this_image['path']) > Setup.f_namemax:
        this_image['path'] =  os.path.normpath(os.path.join( \
          Setup.pathToPicCache, \
          os.path.relpath(pic_path,Setup.albumLoc), \
          '{}.{}.jpg'.format(path_pre,self.getShortenedName(head)) \
        ))

      # One stat checks that the cache path is a non-empty regular file.
      # A missing file, or a zero-byte file from a failed write, is generated again.
      try:
        cache_stat = os.stat(this_image['path'])
        this_image['exists'] = stat.S_ISREG(cache_stat.st_mode) and cache_stat.st_size > 0
      except OSError:
        this_image['exists'] = False
        
        
  def resizeWithPIL(self,this_image):
      with open(self.picPath, 'rb') as f:
        # PIL uses logger to throw crap onto stderr. We'll redirect it for now
        old_stderr = sys.stderr
        with open(os.devnull,'w') as devnull:
          sys.stderr = devnull
          try:
            originalImage = Image.open(f)
          except:
            sys.stderr = old_stderr
            raise
        sys.stderr = old_stderr
        originalImage = _scale_to_8bit(originalImage)
        if self.picOrientation == 3:
          # Rotation 180
          originalImage.draft("RGB",tuple(self.picDim))
          newImage = originalImage.transpose(_transpose_method('ROTATE_180'))
        elif self.picOrientation == 6:
          # Rotation 270
          originalImage.draft("RGB",tuple(self.picDim[::-1]))
          newImage = originalImage.transpose(_transpose_method('ROTATE_270'))
        elif self.picOrientation == 8:
          # Rotation 90
          originalImage.draft("RGB",tuple(self.picDim[::-1]))
          newImage = originalImage.transpose(_transpose_method('ROTATE_90'))
        else:
          # Leave it alone
          originalImage.draft("RGB",tuple(self.picDim))
          newImage = originalImage
        
        newImage = newImage.resize((this_image['width'], this_image['height']), _resample_filter())
        newImage = newImage.convert("RGB")
        newImage.save(this_image['path'])

  def resizeWithIM(self, this_image):
    # add "[0]" to picture path so that imagemagick only looks at the first frame of the file,
    # just in case it is a big video
    this_path = self.picPath + '[0]'
    # ImageMagick reads options before the output file, and -rotate turns
    # clockwise. Pillow's ROTATE_270 and ROTATE_90 turn the other way, so the
    # ImageMagick angles are the clockwise equivalents of those Pillow turns.
    arguments = [Setup.pathToConvert, this_path]
    if self.picOrientation == 3:
      # Rotation 180
      arguments.extend(['-rotate', '180'])
    elif self.picOrientation == 6:
      # Orientation 6 needs a 90 degree clockwise turn.
      arguments.extend(['-rotate', '90'])
    elif self.picOrientation == 8:
      # Orientation 8 needs a 270 degree clockwise turn.
      arguments.extend(['-rotate', '270'])
    if self.picOrientation in (3, 6, 8):
      # convert copies the source orientation onto the output. Clear it so a
      # viewer does not rotate the already corrected thumbnail again.
      arguments.extend(['-orient', 'undefined'])
    arguments.extend([
      '-resize',
      '%sx%s' % (this_image['width'], this_image['height']),
      this_image['path'],
    ])
    try:
      subprocess.check_call(arguments)
    except (OSError, subprocess.CalledProcessError):
      self._discardFailedResize(this_image['path'])
      raise
    # A zero exit status is not enough if convert left no usable file.
    try:
      cache_stat = os.stat(this_image['path'])
      wrote_image = stat.S_ISREG(cache_stat.st_mode) and cache_stat.st_size > 0
    except OSError:
      wrote_image = False
    if not wrote_image:
      self._discardFailedResize(this_image['path'])
      raise IOError('ImageMagick did not write a thumbnail')

  def _discardFailedResize(self, cache_path):
    # Remove a partial output so the next request does not treat it as finished.
    try:
      cache_stat = os.stat(cache_path)
    except OSError:
      return
    if stat.S_ISREG(cache_stat.st_mode):
      try:
        os.remove(cache_path)
      except OSError:
        pass


  def spitOutResizedImage(self, resize_type):
    this_image = self.resizedDict[resize_type]
    # make sure the path to the resized file exists
    [head, tail] = os.path.split(this_image['path'])
    try:
      os.makedirs(head)
    except OSError as exception:
      # On Python 3, FileExistsError is an OSError and Windows uses errno.EEXIST
      # as well. The old WindowsError/183 branch is unnecessary and breaks Unix.
      if exception.errno != errno.EEXIST:
          raise
    [_, tail] = os.path.split(self.picPath)
    [f_name, f_ext] = os.path.splitext(tail)
    writer = self.start_response(
      '200 OK',
      [
        ("Content-Type","image/jpeg"),
        ("Content-Disposition",'attachment; filename="{}".jpeg'.format(f_name))
      ]
    )
    # PIL is usually faster than ImageMagic - but not on Photoshop files
    if Setup.USE_PIL and not f_ext.lower() == 'psd':
      try:
        self.resizeWithPIL(this_image)
      except (IOError,ValueError) as this_exception:
        if 'cannot identify image file' in str(this_exception) or\
           'image has wrong mode'       in str(this_exception):
          # PIL has failed us, try with imagemagick
          self.resizeWithIM(this_image)
        else:
          raise
    else:
      # use imagemagick
      self.resizeWithIM(this_image)
    f = open(this_image['path'],'rb')
    return wsgiref.util.FileWrapper(f, blksize=131072)


  def downloadImage(self, format):
    if format.lower() == self.picFormat.lower():
      # directly output the file
      [_, tail] = os.path.split(self.picPath)
      [f_name, f_ext] = os.path.splitext(tail)
      writer = self.start_response(
        '200 OK',
        [
          ("Content-Type","image/jpeg"),
          ("Content-Disposition",'attachment; filename="{}.{}"'.format(f_name,format.lower()))
        ]
      )
      f = open(self.picPath,'rb')
      return wsgiref.util.FileWrapper(f, blksize=131072)
    
    # convert the file.
    self.resizedDict['original'] = { \
      'exists': False, \
      'path': '', \
      'width': self.picDim[0], \
      'height': self.picDim[1] \
    }
    self.updateResizedImages()
    return self.spitOutResizedImage('original')
    
  def getOriginal(self):
    return self.picPath


  def getResizedPicPath(self, prefix):
    relative_path = os.path.relpath(self.picPath,Setup.albumLoc)
    cache_path = os.path.join(Setup.pathToPicCache, relative_path)
    [head,tail] = os.path.split(cache_path)
    resizedPicPath = os.path.join(head,prefix+"."+tail)
    return os.path.normpath(resizedPicPath)


  def getName(self):
    [head,tail] = os.path.split(self.picPath)
    # split the full path file name to just the name with no extension
    [pic_name, _] = os.path.splitext(tail)
    # make it html-friendly
    pic_name_safe = escape(pic_name,True).encode('ascii','xmlcharrefreplace')
    return pic_name_safe.decode()


  def getFileName(self):
    [head,tail] = os.path.split(self.picPath)
    return tail 

  @staticmethod
  def makePathUrlFriendly(path, use_quote_plus=False):
    # because Windows uses the backslash "\", we must be sure that paths are
    # converted to forward slashes "/" for urls
    url_list = os.path.normpath(path).split(os.sep)
    if use_quote_plus:
      return quote_plus(posixpath.join(*url_list))
    else:
      return quote(posixpath.join(*url_list))
    
  def __str__(self):
    return self.getName()


  def __repr__(self):
    return "Pic(%r)" % self.picPath


  # Python 3 needs a less than method to support sorting.
  def __lt__(self, other):
    return self.getName() < other.getName()
