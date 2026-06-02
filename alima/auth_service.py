from urllib.parse import parse_qs, urlparse

import audible
from audible import Authenticator
from audible.login import build_oauth_url, create_code_verifier
from audible.localization import Locale
from audible.register import register

from .config import Config


MARKETPLACES = {
    "us": "United States",
    "ca": "Canada",
    "uk": "United Kingdom",
    "au": "Australia",
    "fr": "France",
    "de": "Germany",
    "es": "Spain",
    "it": "Italy",
    "in": "India",
    "jp": "Japan",
}


class AuthService:
    def __init__(self, config: Config):
        self.config = config
        self._code_verifier = None
        self._serial = None
        self._domain = None
        self._marketplace = None
        self._auth = None
        self._load_auth()

    def _load_auth(self):
        if self.config.has_auth:
            try:
                self._auth = Authenticator.from_file(
                    str(self.config.AUTH_FILE)
                )
            except Exception:
                self._auth = None

    @property
    def is_logged_in(self):
        return self._auth is not None

    @property
    def auth(self):
        return self._auth

    def get_client(self):
        if not self._auth:
            raise RuntimeError("Not authenticated")
        return audible.Client(auth=self._auth)

    def get_auth_state(self):
        return {
            "logged_in": self.is_logged_in,
            "marketplace": self.config.marketplace,
        }

    def get_login_url(self, marketplace):
        locale = Locale(marketplace)
        self._code_verifier = create_code_verifier()
        self._marketplace = marketplace

        oauth_url, serial = build_oauth_url(
            country_code=locale.country_code,
            domain=locale.domain,
            market_place_id=locale.market_place_id,
            code_verifier=self._code_verifier,
        )

        self._serial = serial
        self._domain = locale.domain

        return {"url": oauth_url}

    def complete_login(self, redirect_url):
        try:
            parsed = urlparse(redirect_url)
            query_params = parse_qs(parsed.query)

            if "openid.oa2.authorization_code" not in query_params:
                return {"success": False, "error": "No authorization code found in redirect URL."}

            authorization_code = query_params["openid.oa2.authorization_code"][0]

            register_data = register(
                authorization_code=authorization_code,
                code_verifier=self._code_verifier,
                domain=self._domain,
                serial=self._serial,
            )

            auth = Authenticator()
            auth.locale = Locale(self._marketplace)
            auth._update_attrs(**register_data)

            auth.to_file(str(self.config.AUTH_FILE), encryption=False)
            self.config.marketplace = self._marketplace
            self._auth = auth

            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def logout(self):
        self._auth = None
        self.config.clear_auth()
        return {"success": True}
