# Method and scoring rules

Fixed on December 23, 2026, before any of the 46 programs was converted.

## What is converted

- Microsoft's Wide World Importers sample, a made-up wholesaler with two SQL Server databases: one that runs the business and one for reporting. MIT licence.
- 46 programs: every stored procedure, function and view in the schemas `Website`, `Integration` and `Application` of the sales database (29) and `Integration` of the reporting database (17), as they stand in the published backup.
- Left out by rule: the generator that invents the sample's data, the JSON web API wrappers, and the setup programs that switch SQL Server features on and off or create roles.

## How

- The converter is Switch 0.2.0, the AI converter in Lakebridge, Databricks' free migration toolkit. It turns each program into a Databricks notebook. It runs in my own Databricks Free Edition workspace with its standard settings and the model `databricks-gpt-oss-120b`, which Databricks hosts. Genie Migrate was tried first, and four small trials ended in an error in this workspace.
- One conversion, no custom instructions. A file is sent again only after a technical failure, up to two times. No file is sent again to get a better answer.
- The sample's tables are loaded into Databricks first, with the same names. My loader chooses the column types, and its choices are in `load_sample.py`. Databricks doesn't allow spaces in table names, so the loader puts an underscore there (`Dimension.Stock_Item`). The converter isn't told. A repair that only applies this renaming is a small fix.
- The original programs run in SQL Server 2022 on the same data with the same inputs.

## Three checks for every program

1. **Converted.** Switch delivered a notebook.
2. **Runs untouched.** The delivered notebook runs in Databricks with the test inputs and no edits. Choosing the right catalog first is allowed.
3. **Same answer.** The rows it returns, or the rows it changes, match SQL Server. Row order counts only where the original asks for an order. Times are compared to the microsecond, the finest Databricks stores. Columns filled with the current time or a new running number are left out.

A program **worked straight away** if it passes all three with no edits.

## When it doesn't pass

I repair it and record every edit as one of two kinds.

- **Small fix:** the original program leaves only one right answer.
- **Decision:** two sensible owners could choose differently, and the business would notice.

## Decisions are counted separately

A program can pass all three checks and still leave a question for a person. I look for these kinds in all 46, whether or not Switch mentions them, and record who raised each one:

- who may run it or see its data
- history that SQL Server keeps by itself
- running numbers, such as invoice numbers
- all-or-nothing changes across several tables
- data that an application sends in a form Databricks doesn't take
- a business rule that looks wrong in the original
