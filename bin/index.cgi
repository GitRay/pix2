#!/usr/bin/env python3

## Copyright (C) 2013-2015 Ray Cathcart (Pix2)
## Copyright (C) 2005, 2006 Karl Chen (QuickyPix)
## Copyright (C) 2005 Hollis Blanchard (QuickyPix)
## Copyright (C) 2005 Demian Neidetcher (Pix)

## This file is part of Pix2.

## Pix2 is free software; you can redistribute it and/or modify it under
## the terms of the GNU General Public License as published by the Free
## Software Foundation; either version 2, or (at your option) any later
## version.

## Pix2 is distributed in the hope that it will be useful, but WITHOUT
## ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
## FITNESS FOR A PARTICULAR PURPOSE.  See the GNU General Public License for
## more details.

## You should have received a copy of the GNU General Public License along
## with Pix2; see the file LICENSE.  If not, write to the Free Software
## Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301,
## USA.

import os
import sys
from Application import Application
from wsgiref.util import guess_scheme

def start_response(status, headers, exc_info=None):
    """'start_response()' callable as specified by PEP 333"""
    assert isinstance(status, str), "Status must be a string"
    assert len(status) >= 4, "Status must be at least 4 characters"
    assert int(status[:3]), "Status message must begin w/3-digit code"
    assert status[3] == " ", "Status message must have a space after code"

    stdout = sys.stdout.buffer
    stdout.write("Status: {}\r\n".format(status).encode('ascii'))
    for header_name, header_value in headers:
      stdout.write("{}: {}\r\n".format(header_name, header_value).encode('latin-1'))
    stdout.write(b"\r\n")
    stdout.flush()

    return stdout.write

  
if __name__=='__main__': 

  # This application is designed to be run from a wsgi server, so this cgi script
  # will just re-use the Application object.
  
  # construct a wsgi-compliant environ dictionary
  environ = dict(os.environ.items())
  environ["wsgi.version"] = (1,0)
  environ["wsgi.scheme"] = guess_scheme(environ)
  environ["wsgi.input"] = sys.stdin.buffer
  environ['wsgi.errors'] = sys.stderr
  environ['wsgi.multithread'] = True
  environ['wsgi.multiprocess'] = True
  environ['wsgi.run_once'] = True
  environ['wsgi.url_scheme'] = environ["wsgi.scheme"]
  
  app = Application()
  result = app(environ, start_response)
  stdout = sys.stdout.buffer
  for chunk in result:
    if chunk:
      stdout.write(chunk)
  stdout.flush()
  if hasattr(result, 'close'):
    result.close()
