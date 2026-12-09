# Documentation

The documentation is build with [Sphinx](https://www.sphinx-doc.org/en/master/index.html).

## Local development

To locally build a live version of this documentation, run `sphinx-autobuild ./docs ./docs/_build`. The HTML pages are
then available on http://127.0.0.1:8000.

## Deployment

The documentation is build inside the `gh-pages` branch and deployed from there. The documentation for the latest
release is then made available [here](https://privateaim.github.io/hub-python-client/).
