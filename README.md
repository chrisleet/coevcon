# coevcon greenery

A one-page site for the coevcon greenery bill of materials: the seven line items with photos, the budget, moss detail, pickup stops and notes.

Live at <https://chrisleet.github.io/coevcon/>.

## Updating

The page is generated from `coevcon_greenery_bill_of_materials.csv`.

```sh
python3 build.py   # rewrites index.html (standard library only)
```

- Rows are grouped by the `Record Type` column: `BOM`, `Summary`, `Coverage`, `Pickup`, `Moss detail`, `Note`.
- Fill in `Confirmed` and `Confirmation Source` on any row to show a green "Confirmed" box with its source. A numbered pickup step with `Confirmed` set is shown as done.
- Photos are matched to `BOM` rows by item name in `photos.json`. An item with no entry gets a placeholder.

## Photos

Product photos belong to their suppliers (IKEA, Heron's Head Nursery, Floral Supply Syndicate) and are shown to identify the items. Two are from Wikimedia Commons, cropped square:

- Sword fern: Forest & Kim Starr, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0), [source](https://commons.wikimedia.org/wiki/File:Starr_070221-4863_Nephrolepis_cordifolia.jpg)
- Cable ties: Silverxxx, [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0), [source](https://commons.wikimedia.org/wiki/File:Cable_ties.jpg)
