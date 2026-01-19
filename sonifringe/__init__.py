"""
SoniFringe - Interferometer Sonification System

A real-time sonification system that converts optical interference patterns
into audio synthesis for live performance.
"""

__version__ = "0.1.0"
__author__ = "Matthew / Science Gallery Performance"

from .app import SoniFringeWindow
from .generator import InterferenceGenerator
from .analysis import FFTAnalyzer

__all__ = ['SoniFringeWindow', 'InterferenceGenerator', 'FFTAnalyzer']
