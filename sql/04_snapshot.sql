-- Use the same history definitions for the fast, published, end-of-analysis snapshot.
create or replace table mart_customers as select * from customers_at(date '2018-08-31');
create or replace table mart_cohorts as select * from cohorts_at(date '2018-08-31');
