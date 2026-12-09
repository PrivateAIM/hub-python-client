=============
Running tests
=============

Tests for the FLAME Hub Client are implemented with `pytest <https://docs.pytest.org/en/stable/>`_. Execute
:console:`pytest tests` in the root directory of this repository to run all tests.

.. hint::

    This assumes that an virtual environment has been setup and activated with `poetry <https://python-poetry.org/>`_.

Furthermore, tests require access to a FLAME Hub instance. Either by connecting an already available instance or by
locally deploying your own Hub.

Tests can be configured in a ``.env.test`` file. Therefore, run :console:`cp .env .env.test` inside the
``hub-python-client`` directory and modify the environment variables. The following variables are available.

.. list-table::
    :header-rows: 1

    * - **Environment variable**
      - **Description**
      - **Default**
    * - PYTEST_CORE_BASE_URL
      - Base URL for the Hub core service.
      - http://localhost:3000/core/
    * - PYTEST_AUTH_BASE_URL
      - Base URL for the Hub auth service.
      - http://localhost:3000/auth/
    * - PYTEST_STORAGE_BASE_URL
      - Base URL for the Hub storage service.
      - http://localhost:3000/storage/
    * - PYTEST_ADMIN_USERNAME
      - Username of the Hub admin.
      - admin
    * - PYTEST_ADMIN_PASSWORD
      - Password for the Hub admin user.
      - start123
    * - PYTEST_DEFAULT_MASTER_IMAGE
      - Name of the master image that is used for testing per default.
      - python/base
    * - PYTEST_ASYNC_MAX_RETRIES
      - Some tests depend on the Hub to finish a task until they can continue. This specifies how often the Hub is asked
        if a specific task has finished until a test is marked as failed.
      - 5
    * - PYTEST_ASYNC_RETRY_DELAY_MILLIS
      - Defines the delay in milliseconds between two retries.
      - 500
    * - PYTEST_HUB_VERSION
      - This was formerly used to define the image version used inside testcontainers. Now, it is only used to keep the
        tested Hub version in this documentation up to date. See ``docs/conf.py`` for more information.
      - None
    * - PYTEST_RESPONSE_TIMEOUT
      - Time to wait for a response from the Hub in seconds.
      - 5


Deploying your own Hub instance
===============================

Clone the Hub deployment repository :console:`git clone https://github.com/PrivateAIM/hub-deployment.git` and navigate
to the ``docker-compose`` directory :console:`cd hub-deployment/docker-compose`. Copy the ``.env.example`` file with
:console:`cp .env.example .env`. Edit the new ``.env`` file and change the ``HUB_IMAGE_TAG`` variable if you need a
specific version of the Hub. The latest version of the FLAME Hub Client is tested with the Hub version |hub_version|.
Now you can run :console:`docker compose up -d` and, after a few minutes, you will be able to access the UI at
http://localhost:3000. In order for ``pytest`` to pick up on the locally deployed instance, you need to modify the
:file:`.env.test` file.


Using testcontainers
====================

.. warning::

    The support for `testcontainers <https://testcontainers-python.readthedocs.io/en/latest/>`_ was dropped with
    v2.2.0.

With ``PYTEST_USE_TESTCONTAINERS=1``, ``pytest`` will spin up all necessary test containers which can take about a
minute. The obvious downsides are that this process takes up significant computational resources and that this is
necessary every time you want to run tests. On the other hand, you can rest assured that all tests are always run
against a fresh Hub instance. For quick development, it is highly recommended to set up you own Hub instance instead.
