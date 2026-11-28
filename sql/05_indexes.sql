-- =====================================================================
-- Precision Engineering Sourcing System - indexes
--
-- InnoDB already indexes every primary key, UNIQUE key and foreign key.
-- These 4 extra indexes support the use case queries that filter on a
-- status and sort by date. Run after 01_schema.sql.
-- See the Indexing page on Confluence for the EXPLAIN tests.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. Maintenance history of one piece of equipment, in date order (UC3).
--    Finds the rows for one EquipmentID and returns them already in
--    date order, so MySQL does not need a separate sort.
-- ---------------------------------------------------------------------
CREATE INDEX idx_maintenance_equipment_date
    ON MaintenanceRecord (EquipmentID, MaintenanceDate);

-- ---------------------------------------------------------------------
-- 2. Exports still outside the company (UC7).
--    Filters on ClearanceStatus ('Shared', 'Leaked') and sorts by
--    ExportDate, using a range scan instead of a full table scan.
-- ---------------------------------------------------------------------
CREATE INDEX idx_export_status_date
    ON ExternalAuditExport (ClearanceStatus, ExportDate);

-- ---------------------------------------------------------------------
-- 3. Damaged or faulty equipment (UC1).
--    Filters on DamagesStatus ('Major', 'Faulty') without scanning
--    every Equipment row.
-- ---------------------------------------------------------------------
CREATE INDEX idx_equipment_damage
    ON Equipment (DamagesStatus);

-- ---------------------------------------------------------------------
-- 4. Inspection reports waiting for review (UC9).
--    Filters on ApprovalStatus ('Pending', 'Rejected') and returns the
--    rows in InspectionDate order.
-- ---------------------------------------------------------------------
CREATE INDEX idx_report_status_date
    ON InitialReport (ApprovalStatus, InspectionDate);

-- ---------------------------------------------------------------------
-- Check (run by hand in MySQL Workbench, not by setup_db.py):
--
-- SELECT TABLE_NAME, INDEX_NAME,
--        GROUP_CONCAT(COLUMN_NAME ORDER BY SEQ_IN_INDEX) AS Columns
--   FROM information_schema.STATISTICS
--  WHERE TABLE_SCHEMA = DATABASE()
--    AND INDEX_NAME LIKE 'idx\_%'
--  GROUP BY TABLE_NAME, INDEX_NAME
--  ORDER BY TABLE_NAME;
-- ---------------------------------------------------------------------
