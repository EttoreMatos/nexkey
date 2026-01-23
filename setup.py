from setuptools import setup

setup(
    name="nexkey",
    version="2.0.0",
    description="Visualizador MIDI Profissional",
    author="Ettore Bruno",
    author_email="ettoremattos@gmail.com",
    packages=["nexkey"],
    scripts=["bin/nexkey"],
    install_requires=[
        "PySide6",
        "mido",
        "python-rtmidi"
    ],
    data_files=[
        ('share/applications', ['data/nexkey.desktop']),
        ('share/icons/hicolor/48x48/apps', ['data/nexkey.png']),
    ],
    options={
        'build_deb': {
            'depends': [
                'python3',
                'python3-pyside6',      # Para sistemas modernos (Ubuntu 22.04+)
                'python3-mido',
                'python3-rtmidi',
                'libxcb-cursor0',
                'python3-pip'           # Adicionei para facilitar se o usuário precisar do pip
            ],
            'section': 'sound',
            'priority': 'optional',
        }
    }
)
