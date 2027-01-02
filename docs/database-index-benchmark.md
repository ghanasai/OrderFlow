# PostgreSQL Index Performance Benchmark

## Objective

Evaluate the impact of a B-tree index on customer-based
order retrieval performance.

## Environment

- PostgreSQL 17.12
- Docker Desktop on Apple Silicon macOS
- Local development environment
- Temporary table with 100,000 orders
- 10,000 customers with 10 orders per customer

## Test Query

SELECT * FROM benchmark_orders WHERE customer_id = 501;

## Optimization

CREATE INDEX idx_benchmark_customer_id
ON benchmark_orders(customer_id);

## Results

| Metric | Without Index | With Index |
|---|---:|---:|
| Execution time | 6.568 ms | 0.082 ms |
| Planning time | 0.218 ms | 0.328 ms |
| Rows returned | 10 | 10 |
| Local buffer accesses | 717 | 12 |
| Execution plan | Sequential Scan | Bitmap Heap/Index Scan |

## Performance Improvement

- Execution speedup: approximately 80.1x
- Execution time reduction: approximately 98.75%

## Storage Trade-off

| Component | Size |
|---|---:|
| Table data | 5736 kB |
| Primary key index | 2208 kB |
| Customer ID index | 936 kB |
| Total indexes | 3144 kB |

The additional customer ID index required storage equivalent
to approximately 16.32% of the table data size.

## Engineering Decision

Index orders.customer_id because retrieving order history
by customer ID is an important application access pattern.

## Limitations

- Single execution before and after indexing.
- Temporary table and local buffer activity.
- Not a production or cold-storage benchmark.
- Write maintenance overhead has not been measured.
- Results represent SQL execution time, not API latency.
- Concurrent workload behavior has not been tested.

Future work includes repeated measurements, percentile
latency analysis and concurrent workload testing.
