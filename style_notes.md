- We don’t enforce referential integrity for foreign keys, that's on the API to get it right. We test this in the database once the data arrives (regular testing with `dbt`), but we don’t want to take down the pipeline if some IDs get out of sync temporarily.

- Great talk on clean code in Python: https://m.youtube.com/watch?v=o9pEzgHorH0
