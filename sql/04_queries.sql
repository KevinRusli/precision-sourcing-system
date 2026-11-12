-- =====================================================================
-- Precision Engineering Sourcing System - evidence queries
--
-- Three things to show: a recursive relationship, a self-join and a CTE.
-- All three use TechnicalRecord (queries 1 to 4). Query 5 is the
-- equipment health view. Run after the seed data is loaded.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. RECURSIVE RELATIONSHIP
--    TechnicalRecord.ParentRecordID is a foreign key to
--    TechnicalRecord.RecordID (see fk_record_parent in 01_schema.sql).
--    This query lists that foreign key from the data dictionary.
-- ---------------------------------------------------------------------
SELECT CONSTRAINT_NAME,
       TABLE_NAME,
       COLUMN_NAME,
       REFERENCED_TABLE_NAME,
       REFERENCED_COLUMN_NAME
  FROM information_schema.KEY_COLUMN_USAGE
 WHERE TABLE_SCHEMA = DATABASE()
   AND TABLE_NAME = 'TechnicalRecord'
   AND REFERENCED_TABLE_NAME = 'TechnicalRecord';

-- ---------------------------------------------------------------------
-- 2. SELF-JOIN
--    TechnicalRecord is joined to itself: "cur" is a version and "prev"
--    is the version it replaced. LEFT JOIN keeps version 1, which has
--    no previous version. A self-join reads exactly one level up.
-- ---------------------------------------------------------------------
SELECT cur.RecordID,
       cur.VersionNumber,
       cur.SpecificationData  AS CurrentSpecification,
       cur.ChangeReason,
       prev.VersionNumber     AS PreviousVersion,
       prev.SpecificationData AS PreviousSpecification
  FROM TechnicalRecord AS cur
  LEFT JOIN TechnicalRecord AS prev
         ON cur.ParentRecordID = prev.RecordID
 WHERE cur.ResourceID = 1
 ORDER BY cur.VersionNumber;

-- ---------------------------------------------------------------------
-- 3. RECURSIVE CTE
--    Full audit trail of one record. The anchor row is the chosen
--    version (RecordID 3); the recursive part keeps following
--    ParentRecordID until it reaches version 1. A self-join cannot do
--    this because the number of levels is not known in advance.
-- ---------------------------------------------------------------------
WITH RECURSIVE VersionHistory AS (
    SELECT t.RecordID,
           t.ParentRecordID,
           t.VersionNumber,
           t.SpecificationData,
           t.ChangeReason,
           t.CreatedAt,
           t.CreatedByID,
           0 AS StepsBack
      FROM TechnicalRecord AS t
     WHERE t.RecordID = 3

    UNION ALL

    SELECT p.RecordID,
           p.ParentRecordID,
           p.VersionNumber,
           p.SpecificationData,
           p.ChangeReason,
           p.CreatedAt,
           p.CreatedByID,
           h.StepsBack + 1
      FROM TechnicalRecord AS p
      JOIN VersionHistory AS h
        ON h.ParentRecordID = p.RecordID
)
SELECT h.RecordID,
       h.VersionNumber,
       h.SpecificationData,
       h.ChangeReason,
       h.CreatedAt,
       e.FullName AS CreatedBy,
       h.ParentRecordID,
       h.StepsBack
  FROM VersionHistory AS h
  JOIN Employee AS e
    ON e.EmployeeID = h.CreatedByID
 ORDER BY h.VersionNumber;

-- ---------------------------------------------------------------------
-- 4. Extra: the latest version of every resource. A record is the
--    latest when no other record names it as parent.
-- ---------------------------------------------------------------------
SELECT r.ResourceName,
       t.RecordID,
       t.VersionNumber,
       t.SpecificationData
  FROM TechnicalRecord AS t
  JOIN SupplyResources AS r
    ON r.ResourceID = t.ResourceID
 WHERE NOT EXISTS (
           SELECT 1
             FROM TechnicalRecord AS child
            WHERE child.ParentRecordID = t.RecordID
       )
 ORDER BY r.ResourceName;

-- ---------------------------------------------------------------------
-- 5. Extra: current health of every piece of equipment (a second CTE,
--    not recursive). The CTE numbers each machine's maintenance jobs
--    from newest to oldest; job number 1 gives the current health.
--    Health is read from the latest job instead of being stored twice.
-- ---------------------------------------------------------------------
WITH RankedMaintenance AS (
    SELECT m.EquipmentID,
           m.MaintenanceDate,
           m.MaintenanceType,
           m.PartServiced,
           m.ProblemFound,
           m.WorkDescription,
           m.HealthAfter,
           ROW_NUMBER() OVER (
               PARTITION BY m.EquipmentID
               ORDER BY m.MaintenanceDate DESC, m.MaintenanceID DESC
           ) AS JobRank,
           COUNT(*) OVER (PARTITION BY m.EquipmentID) AS JobCount
      FROM MaintenanceRecord AS m
)
SELECT q.EquipmentID,
       q.EquipmentName,
       q.EquipmentType,
       COALESCE(r.HealthAfter, 'Not serviced yet') AS CurrentHealth,
       r.MaintenanceDate AS LastMaintenance,
       r.PartServiced    AS LastPartServiced,
       r.ProblemFound    AS LastProblem,
       r.WorkDescription AS LastWorkDone,
       COALESCE(r.JobCount, 0) AS JobCount
  FROM Equipment AS q
  LEFT JOIN RankedMaintenance AS r
         ON r.EquipmentID = q.EquipmentID
        AND r.JobRank = 1
 ORDER BY q.EquipmentName;
