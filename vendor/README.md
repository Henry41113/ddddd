# vendor/

`maigret/` est le dépôt [soxoj/maigret](https://github.com/soxoj/maigret) (licence MIT),
cloné comme sous-module Git. C'est le moteur de recherche de pseudos (plus de 3 000 sites,
dont environ 340 sites français étiquetés `fr`).

- Récupérer ou mettre à jour : `git submodule update --init --remote vendor/maigret`
- Installé par `install.sh` / le `Dockerfile` via `pip install ./vendor/maigret`
  (repli automatique sur la version PyPI si le dossier est vide).
