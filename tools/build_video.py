#!/usr/bin/env python3
"""Сборка ролика с ffmpeg из _bin: python3 tools/build_video.py content/scenes/<имя>.json [доп. ключи]"""
import os, subprocess, sys
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
env = dict(os.environ, PATH=os.path.join(root, '_bin') + os.pathsep + '/opt/homebrew/bin:/usr/local/bin:' + os.environ.get('PATH', ''))
sys.exit(subprocess.call(['node', os.path.join(root, 'content/remotion/build.mjs')] + sys.argv[1:], cwd=root, env=env))
