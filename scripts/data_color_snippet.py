"""Generate the data colouring screenshot used in the docs."""  # noqa: INP001

from pathlib import Path

import polars as pl
from typst import compile_with_warnings

from typ_tables import TypTable

df = pl.DataFrame(
    {
        "product": ["Apples", "Bananas", "Pears", "Plums"],
        "revenue": [1200.5, 950.0, 1432.25, 780.0],
        "region": ["North", "South", "North", "West"],
    }
)

result = (
    TypTable(df, rowname_col="product")
    .data_color(columns="revenue", palette="blues")
    .data_color(columns="region", palette="set1")
    .to_typst()
)

png, warn = compile_with_warnings(
    f"#set page(width: auto, height: auto, margin: 8pt)\n{result}".encode(),
    format="png",
)

png_path = Path("docs/images/data_color.png")
png_path.write_bytes(png)
