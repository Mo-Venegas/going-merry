# Server Panel

Optional (`features.server`). A panel with your server's health digest and checks, plus stats in the header. The original
install read a nightly digest file and ran two checks over ssh; `app/sources/checks.py` and `app/sources/digest.py` are where
you point it at your own setup.
