import click
from src.uploader import Uploader
from src.monitor import start_monitoring

@click.group()
def cli():
    pass

@cli.command()
@click.option('--directory', required=True, type=click.Path(exists=True, file_okay=False), help='The directory of photos to upload.')
def upload(directory):
    """Uploads photos from a directory to Google Photos."""
    click.echo(f"Uploading photos from {directory}")
    
    scopes = ['https://www.googleapis.com/auth/photoslibrary.appendonly']
    uploader = Uploader('photoslibrary', 'v1', scopes)
    uploader.upload_photos(directory)

@cli.command()
@click.option('--directory', required=True, type=click.Path(exists=True, file_okay=False), help='The directory to monitor for new photos.')
@click.option('--no-periodic-scan', is_flag=True, default=False, help='Disable the periodic 10-second scan.')
def monitor(directory, no_periodic_scan):
    """Monitors a directory for new photos and uploads them."""
    click.echo(f"Monitoring {directory} for new files...")
    
    scopes = ['https://www.googleapis.com/auth/photoslibrary.appendonly']
    uploader = Uploader('photoslibrary', 'v1', scopes)
    start_monitoring(uploader, directory, periodic_scan_enabled=not no_periodic_scan)

if __name__ == '__main__':
    cli()