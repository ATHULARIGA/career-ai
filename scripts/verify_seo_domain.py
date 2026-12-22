"""Run after deployment to check the Vercel-managed alias and its TLS certificate."""

import requests


def main():
    for path in ("/", "/interview", "/resume?utm_source=domain-check&ref=one%20two"):
        target = "https://resumate.quest" + path
        for scheme in ("https", "http"):
            url = f"{scheme}://www.resumate.quest{path}"
            response = requests.get(url, allow_redirects=False, timeout=15)
            if scheme == "http" and response.headers.get("Location") == "https://www.resumate.quest" + path:
                assert response.status_code in (301, 308), response.status_code
                response = requests.get(response.headers["Location"], allow_redirects=False, timeout=15)
            assert response.status_code == 308, (url, response.status_code)
            assert response.headers["Location"] == target, (url, response.headers["Location"])
        assert requests.get(target, allow_redirects=False, timeout=15).status_code == 200, target
        print("Verified HTTPS, permanent redirect and destination for", path)


if __name__ == "__main__":
    main()
