import os
import pickle
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

class Uploader:
    def __init__(self, api_service_name, api_version, scopes):
        self.api_service_name = api_service_name
        self.api_version = api_version
        self.scopes = scopes

    def get_credentials(self):
        creds = None
        token_path = 'token.pickle'
        client_secrets_path = 'client_secret.json'

        if os.path.exists(token_path):
            with open(token_path, 'rb') as token:
                creds = pickle.load(token)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(client_secrets_path, self.scopes)
                creds = flow.run_local_server(port=0)
            with open(token_path, 'wb') as token:
                pickle.dump(creds, token)
        return creds

    def upload_photos(self, directory):
        pass
