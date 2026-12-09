# Changelog

## [2.2.0](https://github.com/PrivateAIM/hub-python-client/compare/v2.1.0...v2.2.0) (2026-12-09)


### Features

* status report ([#155](https://github.com/PrivateAIM/hub-python-client/issues/155)) ([a1c9436](https://github.com/PrivateAIM/hub-python-client/commit/a1c9436cb256da0afa64eee67da6f90b5a4f10c0))


### Documentation

* add a small readme on how to use sphinx ([ab94526](https://github.com/PrivateAIM/hub-python-client/commit/ab945267c640dfcdeb4fc7aaa4c649fd785ad55b))
* **fix:** read the tested Hub version from `.env.example` ([5ad8668](https://github.com/PrivateAIM/hub-python-client/commit/5ad8668df1a76a3dafee3d3e1fef8812cb5d0f10))

## [2.1.0](https://github.com/PrivateAIM/hub-python-client/compare/v2.0.0...v2.1.0) (2026-11-24)


### Features

* storage capability tokens ([#152](https://github.com/PrivateAIM/hub-python-client/issues/152)) ([c1dcb35](https://github.com/PrivateAIM/hub-python-client/commit/c1dcb350e5d51c5c2e3b2768163689a7106ef432))

## [2.0.0](https://github.com/PrivateAIM/hub-python-client/compare/v1.1.0...v2.0.0) (2026-10-29)


### ⚠ BREAKING CHANGES

* The default behavior used to be that all nested resources were included. Now, no nested resource is included per default. Users need to explicitly specify the resources to include.

### Features

* specify includable resources ([#149](https://github.com/PrivateAIM/hub-python-client/issues/149)) ([836ac26](https://github.com/PrivateAIM/hub-python-client/commit/836ac26c9420f42e595e70e1cdfd4346a524f5b7))

## [1.1.0](https://github.com/PrivateAIM/hub-python-client/compare/v1.0.0...v1.1.0) (2026-10-16)


### Features

* compatibility for hub v0.18.0 ([#145](https://github.com/PrivateAIM/hub-python-client/issues/145)) ([4e34384](https://github.com/PrivateAIM/hub-python-client/commit/4e34384d781c6aa5ccbf3bfe0308584009a4f3a7))
* enhanced error response model ([#146](https://github.com/PrivateAIM/hub-python-client/issues/146)) ([81cb58c](https://github.com/PrivateAIM/hub-python-client/commit/81cb58ce41fe90d1fe6e18617906db158bfe7fc7))


### Bug Fixes

* transform each filter key in a dotted relation to camel case separately ([#143](https://github.com/PrivateAIM/hub-python-client/issues/143)) ([1314660](https://github.com/PrivateAIM/hub-python-client/commit/13146602e34f20376f37c23690481290ee942dd6))

## [1.0.0](https://github.com/PrivateAIM/hub-python-client/compare/v0.6.0...v1.0.0) (2026-09-21)


### Features

* **build:** deactivate `bump-minor-pre-major` for release-please ([4ac6cef](https://github.com/PrivateAIM/hub-python-client/commit/4ac6cef4338802a6aaaf0a200a5dd2bb37f7d0eb))

## [0.6.0](https://github.com/PrivateAIM/hub-python-client/compare/v0.5.5...v0.6.0) (2026-09-08)


### ⚠ BREAKING CHANGES

* The `Client` model changed.

### Features

* hub v0.15.0 ([#137](https://github.com/PrivateAIM/hub-python-client/issues/137)) ([88398ee](https://github.com/PrivateAIM/hub-python-client/commit/88398ee6049b83acb6110eba16a03590b7c80d8b))

## [0.5.5](https://github.com/PrivateAIM/hub-python-client/compare/v0.5.4...v0.5.5) (2026-08-19)


### Bug Fixes

* set a default factory for `issues` ([bbd0ad3](https://github.com/PrivateAIM/hub-python-client/commit/bbd0ad313b8e79116917a4aa9283f8bfca8472e8))

## [0.5.4](https://github.com/PrivateAIM/hub-python-client/compare/v0.5.3...v0.5.4) (2026-08-10)


### Bug Fixes

* transform property name in sort params to camel case ([1dbbcf0](https://github.com/PrivateAIM/hub-python-client/commit/1dbbcf0433480913f0c8dd1354ce2c164e1d707c))

## [0.5.3](https://github.com/PrivateAIM/hub-python-client/compare/v0.5.2...v0.5.3) (2026-08-07)


### Bug Fixes

* annotate the whole type so that includable and optional fields are found ([f36c7f6](https://github.com/PrivateAIM/hub-python-client/commit/f36c7f6c7431180de6855a09ac8113c611010faa))

## [0.5.2](https://github.com/PrivateAIM/hub-python-client/compare/v0.5.1...v0.5.2) (2026-08-06)


### Bug Fixes

* convert snake case filters to camel case for backwards compatibility ([03ac2dd](https://github.com/PrivateAIM/hub-python-client/commit/03ac2ddc5ed7da39d2c3a4b6b03f4eddf460b9e3))
* **test:** remove xfail from working tests ([ab40a96](https://github.com/PrivateAIM/hub-python-client/commit/ab40a9645a328ee5ac8e1f9950d72da7b4ccb631))

## [0.5.1](https://github.com/PrivateAIM/hub-python-client/compare/v0.5.0...v0.5.1) (2026-08-03)


### Bug Fixes

* correct type annotations for includable attributes ([859163a](https://github.com/PrivateAIM/hub-python-client/commit/859163ac906db225e56a00ea9ed5c46a74c71bc8))

## [0.5.0](https://github.com/PrivateAIM/hub-python-client/compare/v0.4.1...v0.5.0) (2026-08-03)


### ⚠ BREAKING CHANGES

* AuthClient requires authup 1.0.0-beta.57 or newer.

### Features

* hub v0.13.0 ([#130](https://github.com/PrivateAIM/hub-python-client/issues/130)) ([b419de8](https://github.com/PrivateAIM/hub-python-client/commit/b419de8ecebf5956e040371572686d4351aaca3b))

## [0.4.1](https://github.com/PrivateAIM/hub-python-client/compare/v0.4.0...v0.4.1) (2026-07-28)


### Bug Fixes

* client authentication ([#127](https://github.com/PrivateAIM/hub-python-client/issues/127)) ([425c032](https://github.com/PrivateAIM/hub-python-client/commit/425c032d38bc7ff7c5c1db69ec4f315e7718f742))
* make analysis models backwards compatible for older analysis resources ([a2e3fd2](https://github.com/PrivateAIM/hub-python-client/commit/a2e3fd28d7d128d1c6e1d2eea2974992bc24faac))

## [0.4.0](https://github.com/PrivateAIM/hub-python-client/compare/v0.3.0...v0.4.0) (2026-07-27)


### Features

* update to hub v0.12.5 ([#124](https://github.com/PrivateAIM/hub-python-client/issues/124)) ([22f93a6](https://github.com/PrivateAIM/hub-python-client/commit/22f93a60a078da1fbc8da356f6270991af3b5c33))

## [0.3.0](https://github.com/PrivateAIM/hub-python-client/compare/v0.2.16...v0.3.0) (2026-07-23)


### ⚠ BREAKING CHANGES

* All robot related methods and models have been removed. Use the client models and methods instead.

### Features

* per request auth ([#123](https://github.com/PrivateAIM/hub-python-client/issues/123)) ([c9684d4](https://github.com/PrivateAIM/hub-python-client/commit/c9684d4e98f2db0dc8ea6b5106710f19f4e31500))
* upgrade to Hub v0.12.2 ([#118](https://github.com/PrivateAIM/hub-python-client/issues/118)) ([067582b](https://github.com/PrivateAIM/hub-python-client/commit/067582be3d173c649356dc52a96a1e02a1bb9273))


### Bug Fixes

* error response model ([#122](https://github.com/PrivateAIM/hub-python-client/issues/122)) ([85b72c8](https://github.com/PrivateAIM/hub-python-client/commit/85b72c8c0ec69c64a6ac466b07ff881d8db4a6b4))
