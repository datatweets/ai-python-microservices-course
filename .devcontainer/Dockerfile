# Course Dev Container image.
# We build on Microsoft's Python 3.12 image and fix one known problem first:
# the image ships a Yarn apt source whose signing key has expired. That makes
# every `apt-get update` fail, including the one the docker-outside-of-docker
# feature runs. We don't use Yarn, so we just remove that source.
FROM mcr.microsoft.com/devcontainers/python:1-3.12-bookworm

RUN rm -f /etc/apt/sources.list.d/yarn.list
