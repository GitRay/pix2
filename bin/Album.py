import sys, os, string
from html import escape

from Pic import Pic
import Setup

class Album:

  def __init__(self, albumDir, start_response, recurse = 1):
    self.albumDir = albumDir
    self.albums = []
    self.pics   = []
    
    if recurse < 1:
      return

    recurse -= 1
    for entry in sorted(os.listdir(albumDir),reverse=True):
      if entry[0] in ['.',"`","'"] or entry in ['info.txt','captions.txt']:
        # skip files that start with a dot or "grave accent" or single quote, 
        # which was used to ignore photos in yappa. Also skip the yappa-style
        # info.txt or captions.txt files. 
        continue
      #pathAndEntry = '%s%s%s' % (albumDir, os.sep, entry)
      pathAndEntry = os.path.join(albumDir,entry)
      if os.path.isdir(pathAndEntry):
        self.albums.append(Album(pathAndEntry, start_response, recurse=recurse))
      elif os.path.isfile(pathAndEntry):
        # for performance, try to load the saved image metadata
        try:
          self.pics.append(Pic.loadInfoCache(start_response,pathAndEntry))
        except (IOError, EOFError, FileNotFoundError, ValueError, KeyError, TypeError):
          # load from scratch
          try:
            # a missing or invalid cache file is replaced by reading the picture
            self.pics.append(Pic(start_response,pathAndEntry))
          except: 
            print('file in picture folder is not a picture: %s\n  reason: %s' % (pathAndEntry,sys.exc_info()[0]), file=sys.stderr)


  def getAlbums(self):
    return self.albums


  def getNumPics(self):
    return len(self.pics)


  def getFirstPic(self):
    return self.getPics()[0].getFileName()


  def getLastPic(self):
    return self.getPics()[-1].getFileName()


  def getPreviousPic(self, picName):
    return self.getPics()[self.findIndex(picName) - 1].getFileName()


  def getNextPic(self, picName):
    if (picName == ''):
      nextIndex = 0
    else:
      nextIndex = self.findIndex(picName) + 1
      if (nextIndex >= len(self.getPics())):
        nextIndex = 0

    return self.getPics()[nextIndex].getFileName()

  
  def findIndex(self, picName):
    currNum = 0
    for pic in self.getPics():
      if (picName == pic.getFileName()):
        return currNum
      currNum = currNum + 1
    return 0


  def getPics(self):
    process_meta = True
    try:
      metaFile = open('%s%s.meta' % (self.albumDir, os.sep), encoding='utf-8')
    except IOError:
      process_meta = False

    displayPics = []
    copyOfPics = self.pics[:]
    if process_meta:
      with metaFile:
        displayPics = []
        inDescription = False
        for metaLine in metaFile:
          if metaLine.find('<album description>') == 0:
            inDescription = True
            continue
          elif metaLine.find('</album description>') == 0:
            inDescription = False
            continue
          if inDescription:
            continue
          if '=' in metaLine:
            splitMetaLine = metaLine.split('=')
            currMetaImage = splitMetaLine[0].strip()
            for currPic in copyOfPics:
              if (currMetaImage == currPic.getFileName()):
                displayPics.append(currPic)
                copyOfPics.remove( currPic)
                break

    # we got the ordered ones, now get the rest
    copyOfPics.sort()
    displayPics.extend(copyOfPics)
    
    # rifle through pics and eliminate any that don't exist
    pics_to_return = []
    for this_pic in displayPics:
      if this_pic.isPic:
        pics_to_return.append(this_pic)
    
    return pics_to_return


  def getName(self):
    # A trailing separator makes split() return an empty name.
    [head,tail] = os.path.split(self.albumDir.rstrip('/\\'))
    return escape(tail,True).encode('ascii','xmlcharrefreplace')


  def getLinkPathRaw(self):
    #path should be relative to pics directory
    path = os.path.relpath(self.albumDir, Setup.albumLoc)
    return path
        
  def getLinkPath(self):
    path = self.getLinkPathRaw()
    # make it safe for url
    path = Pic.makePathUrlFriendly(path,use_quote_plus=True)
    return path


  def getBreadCrumb(self):
    linkPath = self.getLinkPathRaw()
    breadCrumb   = []
    runningCrumb = ''

    while linkPath != '' and linkPath != '.':
      [head,tail] = os.path.split(linkPath)
      runningCrumb = head
      breadCrumb.append( '<a href="?album=%s">%s</a>' % ( \
        Pic.makePathUrlFriendly(linkPath), \
        escape(tail,True).encode('ascii','xmlcharrefreplace').decode('ascii') \
      ))
      linkPath = head


    return breadCrumb
  
  def getDescription(self):
    # TODO: support yappa-style info.txt and caption.txt files
    try:
      metaFile = open('%s%s.meta' % (self.albumDir, os.sep), encoding='utf-8')
    except:
      return ''

    description = [] 
    startReading = 0
    with metaFile:
      for metaLine in metaFile:
        #if string.find(metaLine, '<album description>') == 0:
        if metaLine.find('<album description>') == 0:
          startReading = 1
        #elif string.find(metaLine, '</album description>') == 0:
        elif metaLine.find('</album description>') == 0:
          startReading = 0 

        if startReading:
          description.append(metaLine)
    #return string.join(description[1:])
    return ''.join(description[1:])