import time
import click
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class NewFileHandler(FileSystemEventHandler):
    def __init__(self, uploader):
        self.uploader = uploader

    def on_created(self, event):
        if not event.is_directory:
            click.echo(f"New file detected: {event.src_path}")
            self.uploader.upload_single_file(event.src_path)

def start_monitoring(uploader, directory, periodic_scan_enabled=True):
    click.echo(f"Monitoring {directory}...")
    click.echo("New files will be uploaded instantly via watchdog.")
    if periodic_scan_enabled:
        click.echo("A full directory scan will run every 10 seconds as a fallback.")

    event_handler = NewFileHandler(uploader)
    observer = Observer()
    observer.schedule(event_handler, directory, recursive=False)
    observer.start()

    if periodic_scan_enabled:
        # Perform an initial scan to upload any pre-existing files
        click.echo("Performing initial scan of the directory...")
        uploader.upload_photos(directory)
        last_check = time.time()

    try:
        while True:
            if periodic_scan_enabled and (time.time() - last_check >= 10):
                click.echo("Performing periodic scan...")
                uploader.upload_photos(directory)
                last_check = time.time()
            time.sleep(1)  # Keep the loop responsive
    except KeyboardInterrupt:
        click.echo("\nStopping monitor.")
        observer.stop()
    observer.join()
    click.echo("Monitor stopped.")
