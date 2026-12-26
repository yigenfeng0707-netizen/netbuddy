-- NetBuddy教学数据库结构示例
CREATE TABLE IF NOT EXISTS competition (competition_id TEXT PRIMARY KEY, competition_name TEXT NOT NULL, business_line TEXT);
CREATE TABLE IF NOT EXISTS competition_period (period_id TEXT PRIMARY KEY, competition_id TEXT NOT NULL, period_name TEXT NOT NULL, start_date TEXT, end_date TEXT, sequence_no INTEGER);
CREATE TABLE IF NOT EXISTS metric_definition (metric_id TEXT PRIMARY KEY, metric_name TEXT NOT NULL, unit TEXT, direction TEXT NOT NULL, baseline_value REAL, challenge_value REAL, red_threshold REAL);
CREATE TABLE IF NOT EXISTS city_info (city_id TEXT PRIMARY KEY, city_name TEXT NOT NULL, area TEXT, city_type TEXT);
CREATE TABLE IF NOT EXISTS metric_result (period_id TEXT NOT NULL, metric_id TEXT NOT NULL, city_id TEXT NOT NULL, actual_value REAL, import_batch TEXT, source_file TEXT, PRIMARY KEY(period_id,metric_id,city_id));
CREATE TABLE IF NOT EXISTS work_order (work_order_id TEXT PRIMARY KEY, period_id TEXT, city_id TEXT, metric_id TEXT, problem_desc TEXT, suggestion TEXT, status TEXT);
