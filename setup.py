from setuptools import setup

APP = ['run.py']
DATA_FILES = [
    ('gui', [
        'alima/gui/index.html',
    ]),
    ('gui/css', [
        'alima/gui/css/style.css',
    ]),
    ('gui/js', [
        'alima/gui/js/api.js',
        'alima/gui/js/app.js',
        'alima/gui/js/auth.js',
        'alima/gui/js/library.js',
        'alima/gui/js/downloads.js',
        'alima/gui/js/settings.js',
    ]),
]

OPTIONS = {
    'argv_emulation': False,
    'iconfile': None,
    'packages': [
        'alima',
        'alima.snowcrypt',
        'audible',
        'httpx',
        'webview',
        'Crypto',
        'bs4',
        'PIL',
        'pbkdf2',
        'pyaes',
        'rsa',
    ],
    'plist': {
        'CFBundleName': 'Alima',
        'CFBundleDisplayName': 'Alima',
        'CFBundleIdentifier': 'net.snowskeleton.alima',
        'CFBundleVersion': '1.0.0',
        'CFBundleShortVersionString': '1.0.0',
        'NSHighResolutionCapable': True,
    },
}

setup(
    app=APP,
    name='Alima',
    data_files=DATA_FILES,
    options={'py2app': OPTIONS},
    setup_requires=['py2app'],
)
