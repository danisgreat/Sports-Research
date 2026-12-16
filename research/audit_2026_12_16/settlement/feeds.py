from .capture import URLS, ThreadPoolExecutor, probe

SOURCES = {
    "wnbl": "jacquietran/wnblr",
    "saudi": "alioh/Saudi-Professional-League-Datasets",
    "india": "gautam0826/Indian-Super-League-Data",
}
URLS.update(
    {
        name: f"https://codeload.github.com/{repo}/zip/HEAD"
        for name, repo in SOURCES.items()
    }
)
URLS.update(
    {
        f"cup{year}": f"https://data.j-league.or.jp/SFMS01/search?competition_years={year}&competition_frame_ids=11"
        for year in range(2012, 2027)
    }
)
if __name__ == "__main__":
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(probe, [*SOURCES, *[f"cup{y}" for y in range(2012, 2027)]]))
