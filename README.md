# Requests outbound preview

This Python example prepares a fixed synthetic GET request with Requests and
returns a compact JSON preview. It does not send the request. The preview records
whether an Authorization header was supplied and omits its value, the host and
the query.

```python
from preview import preview

print(preview({
    "method": "GET",
    "url": "https://example.invalid/items",
    "headers": {"Accept": "application/json", "Authorization": "synthetic-token"},
}))
```

```json
{"method":"GET","path":"/items","authorization_present":true,"accept":"application/json"}
```

Omit Authorization to get `false`. The input requires `Accept: application/json`.
Field and header names are case-sensitive. Unsupported fields, methods, URLs,
header values and preparation failures return `{"error":"INVALID_INPUT"}`.

With Python 3.11 or later, install the pinned dependency and run the offline
suite from the repository root.

```sh
python -m pip install -r requirements.txt
python -B -m unittest -v test_preview
```

The suite uses synthetic values and guards Python's Requests transport and
socket entry points. Installation uses a package index unless you provide a
local copy of the dependencies.

The [Requests 2.34.2 release][release] and [PyPI distribution][pypi] correspond to
commit `6e83187b8feb273ed4c6cdab5efd8d54901dfab3`. Requests is maintained by the
upstream project under its [Apache-2.0 license][license] and [notice][notice].

[release]: https://github.com/psf/requests/releases/tag/v2.34.2
[pypi]: https://pypi.org/project/requests/2.34.2/
[license]: https://github.com/psf/requests/blob/6e83187b8feb273ed4c6cdab5efd8d54901dfab3/LICENSE
[notice]: https://github.com/psf/requests/blob/6e83187b8feb273ed4c6cdab5efd8d54901dfab3/NOTICE
