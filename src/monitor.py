import time
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class NewFileHandler(FileSystemEventHandler):
    def __init__(self, uploader, directory):
        self.uploader = uploader
        self.directory = directory

    def on_created(self, event):
        if not event.is_directory:
            self.uploader.upload_photos(self.directory)

def start_monitoring(uploader, directory):
    event_handler = NewFileHandler(uploader, directory)
    observer = Observer()
    observer.schedule(event_handler, directory, recursive=False)
    observer.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()
