---
hide:
  - navigation
  - footer
comments: true
---

# InvenioRDM Starter

![Screenshot](assets/screenshot.png)

## Introduction

InvenioRDM is the open source turn-key research data management platform, with detailed documentation available [here](https://inveniordm.docs.cern.ch). InvenioRDM Starter facilitates deployment and configuration of InvenioRDM, allowing you to run InvenioRDM on your local computer within 15 min. This is achieved by providing

* a prebuilt Invenio-App-RDM Docker image.
* a Docker Compose configuration file with sensible defaults.

InvenioRDM Starter open source software and is coordinated by the InvenioRDM partner [Front Matter](https://front-matter.io).

## Requirements

* Docker Desktop ([Windows](https://docs.docker.com/desktop/install/windows-install/), [macOS](https://docs.docker.com/desktop/install/mac-install/), [Linux](https://docs.docker.com/desktop/install/linux-install/)) or Docker Engine ([Linux](https://docs.docker.com/engine/install/))

A local installation of Python or Invenio-CLI is not required. A git client is recommended but not required.

## Quickstart

Download the `docker-compose.yml` file from the [InvenioRDM Starter git repository](https://github.com/front-matter/invenio-rdm-starter). Alternatively, clone the repository with git.

```bash
git clone https://github.com/front-matter/invenio-rdm-starter.git
```

```bash
cd invenio-rdm-starter
```

Run `docker-compose up` in the same directory as the `docker-compose.yml` file.

```bash
docker compose up
```

When you run Docker Compose for the first time, run the setup script to set up the InvenioRDM database and Elasticsearch indexes.

```bash
docker exec -it invenio-rdm-starter-worker-1 setup.sh
```

Open a web browser and navigate to [https://localhost](https://localhost). One default admin user (email `admin@inveniosoftware.org`) is created during setup. Go to [https://localhost/lost-password/](https://localhost/lost-password/) to trigger a password reset - you find the reset link in the Docker Compose logs. Follow the link and set a new password:

![Reset Password](assets/reset-password.png)

## Configuration

The `docker-compose.yml` configuration can be modified to suit your needs using environment variables in an `.env` file in the same folder:

### Flask

* `INVENIO_APP_ALLOWED_HOSTS` - The allowed hosts for InvenioRDM, defaults to `['0.0.0.0', 'localhost', '127.0.0.1']`. Set to specific IP addresses or hostnames in publicly accessible deployments.

### Flask-SQLAlchemy

* `INVENIO_SQLALCHEMY_DATABASE_URI` - The database URI used by InvenioRDM, defaults to `postgresql+psycopg2://${POSTGRES_USER:-inveniordm}:${POSTGRES_PASSWORD:-inveniordm}@db/${POSTGRES_DB:-inveniordm}`, using the Postgres service provided by Docker Compose, and its `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB` environment variables (see below).
    
### Flask-Babel

* `INVENIO_BABEL_DEFAULT_LOCALE` - The default locale used by InvenioRDM, defaults to `en`.
* `INVENIO_BABEL_DEFAULT_TIMEZONE` - The default timezone used by InvenioRDM, defaults to `UTC`. 

### Invenio-App

* `INVENIO_CACHE_TYPE` - The cache type used by InvenioRDM, defaults to `flask_caching.backends.RedisCache`.
* `INVENIO_CACHE_REDIS_URL` - The Redis cache used by InvenioRDM, defaults to `redis://cache:6379/0`.
* `INVENIO_ACCOUNTS_SESSION_REDIS_URL` - The accounts session Redis cache used by InvenioRDM, defaults to `redis://cache:6379/1`.
* `INVENIO_CELERY_RESULT_BACKEND` - The Celery result backend used by InvenioRDM, defaults to `redis://cache:6379/2`.
* `INVENIO_RATELIMIT_STORAGE_URL` - The ratelimit Redis cache used by InvenioRDM, defaults to `redis://cache:6379/3`.
* `INVENIO_COMMUNITIES_IDENTITIES_CACHE_REDIS_URL` - The communities Redis cache used by InvenioRDM, defaults to `redis://cache:6379/4`.
* `INVENIO_CELERY_BROKER_URL` - The Celery Redis broker used by InvenioRDM, defaults to `redis://cache:6379/5`.

* `INVENIO_PROXYFIX_CONFIG` - The X-Forwarded-* headers trusted from the proxies in front of InvenioRDM, defaults to `{'x_for': 2, 'x_proto': 1}` (Traefik, then Caddy).
* `INVENIO_SECRET_KEY` - The secret key used by InvenioRDM, defaults to `changeme`.

### Invenio-Theme

* `INVENIO_THEME_LOGO` - The logo of the menubar, defaults to `images/starter-white.svg`, InvenioRDM's own logo. The Starter marks itself with an amber "STARTER" ribbon across the menubar's top-left corner.
* `INVENIO_THEME_FRONTPAGE_TITLE` - The frontpage title used by InvenioRDM, defaults to `InvenioRDM Starter`. The front page shows invenio-pidbox's metrics in its place, so it shows only with `INVENIO_PIDBOX_FRONTPAGE_METRICS=False`.
* `INVENIO_THEME_SHOW_FRONTPAGE_INTRO_SECTION` - Set to `True` to show the frontpage intro section, defaults to `False`.
* `INVENIO_THEME_FRONTPAGE_SUBTITLE` - The frontpage subtitle, shown below the title, so also only with `INVENIO_PIDBOX_FRONTPAGE_METRICS=False`.

### Front page text

The box above the front page's metrics and the boxes of its sidebar are pages, which admins edit under **Administration > Site management > Pages**, in each language the site has, without a deploy. The setup script creates them from `app_data/pages.yaml`; on an existing site run `invenio rdm pages create` once. Pages that already exist are kept, so edits survive.

* `/about` - its **Content** can be a box at the top of the front page, saying what the repository holds ("Metadata and content from the Journal of Open Source Software (JOSS) archived in InvenioRDM Starter. This is a demo site and content and metadata are regularly cleared.", in English, German, French and Spanish), with `STARTER_FRONTPAGE_ABOUT_PAGE` set to `/about`. It is unset: the front page starts with the Starter Packs, and the page is shown at `/about` only.
* `/about/why` - "Why InvenioRDM Starter?", a box of the front page's sidebar: the page's **Title** is the box's header, its **Content** the box. `STARTER_FRONTPAGE_SIDEBAR_PAGES` lists the pages shown as boxes, in order.

The front page shows no metrics (`INVENIO_PIDBOX_FRONTPAGE_METRICS=False`). The menubar keeps InvenioRDM's **Communities**: every community of the Starter could become a Starter Pack.

The front page's carousel shows the featured communities, the Starter Packs, under InvenioRDM's heading, `Featured communities`; `INVENIO_STARTER_FRONTPAGE_FEATURED_TITLE` sets another (translated where the Starter's catalogs have it).

### Starter Packs

A Starter Pack is the content an InvenioRDM Starter instance can start with: a collection of works defined by one PID, such as a journal's ISSN or a university's ROR id, and modelled as an InvenioRDM community. The packs are listed in `app_data/starter_packs.yaml`, each with a slug, title, type, description, website and logo (an image in `app_data/starter_packs`, at most 1 MB, set while the community has none).

A pack's community type says what kind of collection it is: `journal`, `blog`, `repository`, `organization` or `funder` (`app_data/vocabularies/community_types.yaml`, which also has InvenioRDM's `event`, `topic` and `project`).

Nothing else marks a community as a pack: invenio-pidbox's jobs offer the communities of these types (`PIDBOX_JOBS_COMMUNITY_TYPES`), and the jobs below take the packs `starter_packs.yaml` names.

The **Sync starter packs** job (Administration > Jobs) creates the community of each pack that doesn't have one, gives an existing one the pack's type (leaving what admins edited in its settings), and adds the community and resource types the vocabularies lack on an instance set up before them (`app_data/vocabularies/community_types.yaml`, `resource_types.yaml`). It also features every pack's community, so that the front page's carousel of featured communities shows the Starter Packs, all of them. The packs:

* `joss` (journal) - the [Journal of Open Source Software](https://joss.theoj.org), with PDFs and software archives: the content of demo.front-matter.de.
* `mhh` (organization) - the works of authors affiliated with the [Medizinische Hochschule Hannover](https://www.mhh.de) (ROR [00f2yqf98](https://ror.org/00f2yqf98)).
* `wellcome` (funder) - the grants awarded by [Wellcome](https://wellcome.org) (ROR [029chgv08](https://ror.org/029chgv08)) and the publications they funded.
* `rzepa` (blog) - [Henry Rzepa's Blog](https://www.ch.ic.ac.uk/rzepa/blog/), chemistry with a twist, as archived by [Rogue Scholar](https://rogue-scholar.org/communities/rzepa) (DOI 10.59350/rzepa).

One more is defined but commented out in `starter_packs.yaml`, for later: `leeds` (repository, [Research Data Leeds](https://archive.researchdata.leeds.ac.uk), DataCite client `bl.leeds`).

A Starter Pack's community is curated: public, its records added by its curators rather than submitted. `INVENIO_STARTER_PACKS_FILE` names another definitions file.

A pack's `organizations`, ROR ids, are its community's organizations: `mhh` names 00f2yqf98. With `PIDBOX_RECORD_RELATIONS` on, as in the Starter, invenio-pidbox resolves them from the commonmeta store rather than the affiliations vocabulary, so any ROR organization will do, and the community's settings search the store's organizations too.

Its custom fields, in the `rs` namespace as on Rogue Scholar, say which works a pack holds. They are set from `starter_packs.yaml` when the job creates the community, and admins edit them in the community's settings (section **Starter Pack**):

| Field | | `joss` | `mhh` |
| --- | --- | --- | --- |
| `rs:issn` | the journal's ISSN | 2475-9066 | |
| `rs:doi` | the DOI of the blog or journal | | |
| `rs:prefix` | the DOI prefix | 10.21105 | |
| `rs:language` | the language (`languages` vocabulary) | eng | deu |
| `rs:license` | the license (`licenses` vocabulary) | cc-by-4.0 | |

The setup creates the fields' search mappings (`invenio communities custom-fields init`); an instance set up before them needs that run once.

Grants are records of resource type **Award** (`award` in `app_data/vocabularies/resource_types.yaml`; DataCite `Award`, schema.org `MonetaryGrant`), for a funder's pack to hold its awards beside the works they funded. They mostly come in through the imports. The type is tagged `depositable` as well as `linkable`: InvenioRDM refuses a record whose resource type isn't depositable, an imported one too, so the upload form offers Award as well. On an instance set up before it, the **Sync starter packs** job adds it to the resource types, as it adds the community types, and gives an Award added earlier with `linkable` alone the `depositable` tag; an entry keeps everything else admins edited.

A funder's pack is filled by invenio-pidbox's **Import works by funder** job (Administration > Jobs): given the funder's ROR ID, it imports the works whose funding names that funder, the grants it made (Crossref grants, DataCite Awards, as Award records) and the works those grants funded, a page at a time, into the pack's community. For `wellcome`, run it with **Funder ROR ID** `029chgv08` and **Community** `wellcome`; page 1 of 1000 works first, then the pages after it, or page 999 for all of them. **Import works by ROR ID** is not the one for a funder: it imports the works the organization's own staff wrote.

A funder's community holds both, its grants and the works they funded, and its search has a switch in the sidebar for them, above InvenioRDM's **Versions**: **Awards**, off for the works, on for the awards. It narrows the query as the versions switch does, so the facets count what the list shows; on the API, `awards=exclude` and `awards=only` do the same for any community's records (`/api/communities/<slug>/records`). An organization's community has the switch too. A funder's community opens with its awards, an organization's with its works; communities of other types have no switch. The awards name the funder as their creator and the investigators, with their affiliations, as contributors, so with the switch on the **Author affiliations** and **Author identifiers** facets count the contributors, as **Contributor affiliations** and **Contributor identifiers**. Its metrics count the awards (invenio-pidbox's `PIDBOX_COMMUNITY_METRICS_TYPES`), their ORCID and ROR ID cards the contributors too: the **ROR ID** card, the share of awards with an investigator's affiliation, takes the place of **References**, and the place of the **Open License** ring stays empty.

An organization's page (`/organizations/<ror>`) with awards has the same switch above the facets of its works, in place of the **All**, **Funded** and **Affiliated** buttons: it opens with the works, or with the awards when the organization has nothing else, and its metrics count what the list opens with (invenio-pidbox's `PIDBOX_AWARDS_SWITCH`, which the Starter turns on; `awards=exclude|only` works on `/api/records` too). A person's page (`/people/<orcid>`) has it too when the person works on awards, named among their contributors as an investigator.

An award's citations are the publications it funded, the works whose funding names the grant: its page lists them as **Citations**, a page at a time (`STARTER_CITATIONS_PAGE_SIZE`), and its statistics and search result count them, as the funder community's **Cited Awards** card does. A work names a grant by its funder and number only, written its own way (`085477/Z/08/Z`, `WT085477MA`); the commonmeta store finds the grant, gives the work's funding its DOI, and links the work to it (`HasGrant` in `pid_relations`, commonmeta-rs 0.12.29+). invenio-pidbox's **Refresh citations** job keeps those links with the award's citations, and **Read works** reads the works, as for citations.

### Invenio-Records-Resources

* `INVENIO_SITE_UI_URL` - The site UI URL used by InvenioRDM, defaults to `https://localhost`.
* `INVENIO_SITE_API_URL` - The site API URL used by InvenioRDM, defaults to `https://localhost/api`.

### Invenio-RDM-Records

* `INVENIO_DATACITE_ENABLED` - Set to `True` to enable DataCite, defaults to `False`.
* `INVENIO_DATACITE_USERNAME` - The DataCite username used by InvenioRDM.
* `INVENIO_DATACITE_PASSWORD` - The DataCite password used by InvenioRDM.
* `INVENIO_DATACITE_PREFIX` - The DataCite DOI prefix used by InvenioRDM.
* `INVENIO_DATACITE_TEST_MODE` - Set to `True` to enable DataCite test mode, defaults to `True`.
* `INVENIO_DATACITE_DATACENTER_SYMBOL` - The DataCite datacenter symbol (e.g. `CERN:ZENODO`) used by InvenioRDM.

* `INVENIO_RDM_ALLOW_METADATA_ONLY_RECORDS` - Set to `True` to allow metadata-only records, defaults to `True`.
* `INVENIO_RDM_ALLOW_RESTRICTED_RECORDS` - Set to `True` to allow restricted records, defaults to `True`.
* `INVENIO_RDM_CITATION_STYLES_DEFAULT` - The default citation style used by InvenioRDM, defaults to `apa`.

### Invenio-Accounts

* `INVENIO_ACCOUNTS_LOCAL_LOGIN_ENABLED` - Set to `True` to enable local login, defaults to `True`.

### OAI-PMH

* `INVENIO_OAISERVER_ID_PREFIX` - The OAI-PMH ID prefix used by InvenioRDM, defaults to `invenio-rdm`.

### Invenio-Search

* `INVENIO_SEARCH_BACKEND` - Where search runs: `paradedb` (the default) in the PostgreSQL database with pg_search, or `opensearch` in an external OpenSearch cluster.
* `INVENIO_SEARCH_HOSTS` - The OpenSearch host and port, with `INVENIO_SEARCH_BACKEND=opensearch`, e.g. `['search.example.org:9200']`. Empty by default (`localhost:9200`).
* `INVENIO_SEARCH_INDEX_PREFIX` - The search index prefix used by InvenioRDM, defaults to `invenio-rdm-`.

### Logging

* `INVENIO_LOG_LEVEL` - The console and file log level of web and worker, defaults to `WARNING`.

### Invenio-Mail

* `INVENIO_MAIL_SUPPRESS_SEND` - Set to `True` to suppress sending emails, defaults to `True`. Useful for development and testing.

### Invenio-S3

* `INVENIO_S3_ENDPOINT_URL='http://localhost:9000/'` - The S3 compatible endpoint.
* `INVENIO_S3_ACCESS_KEY_ID='CHANGE_ME'` - S3 access key id
* `INVENIO_S3_SECRET_ACCESS_KEY='CHANGE_ME'` - S3 secret access key
* `INVENIO_S3_REGION_NAME='us-east-1'` - S3 region
* `INVENIO_S3_BUCKET_NAME=` - S3 bucket name

### Starting afresh

* `INVENIO_STARTER_DELETE_ALL_RECORDS_ENABLED` - Set to `True` to allow the **Delete all records** job (Administration > Jobs), defaults to `False`. Meant for a demo whose records are imported and can be imported again: the job deletes every record, with its drafts, versions, requests about it and its PIDs, and empties the record indices. Users, communities, vocabularies, pages and jobs stay. It starts as a dry run that only counts, and refuses where a DOI was minted here (DataCite or Crossref), as those would stay registered without a record. Never set it on an instance with data of its own.

## Architecture

InvenioRDM Starter differs from the `Dockerfile` and `docker-compose.yml` generated by
the `invenio-cli` command-line tool in the following ways:

* `invenio-cli`, a local Python installation, and a Python virtual environment are not used on the host computer.
* The [invenio-app-rdm](https://github.com/front-matter/invenio-rdm-starter/pkgs/container/invenio-rdm-starter) prebuilt Docker image provided by InvenioRDM Starter is used instead of building the image locally.
* [Debian Bookworm](https://www.debian.org/releases/bookworm/) is used as the Docker image Linux distribution instead of `Almalinux`.
* The Docker image uses `Python 3.13` (not `3.9`) and `Node 20` (not `18`).
* The Docker image uses `Granian` as the WSGI server instead of `uwsgi`.
* Docker Compose uses `Caddy` as the reverse proxy server instead of `Nginx`. InvenioRDM Starter will run locally at `https://localhost`, and uses a self-signed ssl certificate issued by `Caddy`.
* Docker Compose uses `Redis` as the message broker instead of `RabbitMQ`
* Initial setup happens via a script running at container startup instead of via invenio-cli.

## FAQ

### Where can I ask questions about InvenioRDM Starter?

You can ask both InvenioRDM Starter and general InvenioRDM questions in the Inveniosoftware Discord Chatroom [https://discord.gg/8qatqBC](https://discord.gg/8qatqBC).

### How do I get a secure SSL certificate on localhost?

The Caddy reverse proxy auto-generates a self-signed SSL certificate on localhost. This is an intermediary certificate, the corresponding root certificate isn't automatically used in a Docker Compose setup. You can copy the root certificate (Caddy Local Authority - 2024 ECC Root) from your running Caddy container (data/caddy/pki/local/root.crt) into your operating system certificate store. The root certificate only works on localhost and is valid for 10 years.

Alternatively allow requests to localhost over HTTPS even when an invalid certificate is presented. In Chrome go to chrome://flags/#allow-insecure-localhost and enable the flag.

### How do I delete the InvenioRDM Postgres database?

```bash
docker exec -it invenio-rdm-starter-web-1 invenio db drop --yes-i-know
```

### How do I remove the InvenioRDM search indexes?

```bash
docker exec -it invenio-rdm-starter-web-1 invenio index destroy --force --yes-i-know
```

### How do I schedule a reindex of the InvenioRDM database?

```bash
docker exec -it invenio-rdm-starter-web-1 invenio rdm rebuild-all-indices
```

### How do I add vocabularies to a running InvenioRDM instance, e.g. names or affiliations?

```bash
docker exec -it invenio-rdm-starter-web-1 invenio rdm-records add-to-fixture affiliations
```

### Isn't InvenioRDM depending on Python 3.9?

InvenioRDM Starter uses Python 3.13 ([the current version](https://devguide.python.org/versions/)), but doesn't use any features of Python 3.10-3.13. Please report any Python 3.13-related issues you encounter. Python 3.9 reaches end-of-life in October 2025.

### Don't I need RabbitMQ for the InvenioRDM message broker?

The Python Celery framework can [use either Redis or RabbitMQ](https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/index.html) as the message broker (and Redis as the backend).

### Why use Debian instead of Almalinux as Linux distribution for the Docker image?

The [official Python Docker images](https://hub.docker.com/_/python) use either Debian or Alpine, making them a good starting point (e.g. security fixes) for the InvenioRDM Docker image. Almalinux has a [complicated relationship with RedHat Linux](https://almalinux.org/blog/future-of-almalinux/). Alpine generates smaller images compared to Debian but most developers are less familar with Alpine and some people [report issues](https://pythonspeed.com/articles/alpine-docker-python/) with building Python packages on Alpine. InvenioRDM Starter uses Debian 12 (Bookworm), released in June 2023.

### Why use `Granian` instead of `uwsgi` as the Python application server?

Granian is a fast application server written in Rust, which also serves the static files itself, so no extra web server is needed for them. More importantly InvenioRDM Starter uses one configuration and Docker container for both the web UI and API, simplifying deployment.
