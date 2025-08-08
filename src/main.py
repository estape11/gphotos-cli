import click

@click.group()
def cli():
    pass

@cli.command()
@click.option('--directory', required=True, type=click.Path(exists=True, file_okay=False), help='The directory of photos to upload.')
def upload(directory):
    """Uploads photos from a directory to Google Photos."""
    click.echo(f"Uploading photos from {directory}")

if __name__ == '__main__':
    cli()
