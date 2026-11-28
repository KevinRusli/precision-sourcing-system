-- =====================================================================
-- Precision Engineering Sourcing System - use cases UC1 to UC12
--
-- Run after python setup_db.py --reset, in this order (UC4, UC6, UC8,
-- UC11 and UC12 change the data and later use cases depend on them).
-- Statements marked MUST FAIL are commented out. Remove "-- " to see
-- the database reject them.
-- =====================================================================
-- =====================================================================
-- UC1
-- =====================================================================
SELECT q.EquipmentID,
       q.EquipmentName,
       q.DamagesStatus,
       s.CompanyName      AS Supplier,
       s.ContactInfo      AS SupplierContact,
       o.OrderID,
       o.OrderDate,
       r.ResourceName,
       p.ProjectName,
       i.ApprovalStatus   AS InspectionResult,
       i.FindingsSummary
  FROM Equipment AS q
  JOIN SupplyOrder     AS o ON o.OrderID    = q.OrderID
  JOIN Supplier        AS s ON s.SupplierID = o.SupplierID
  JOIN SupplyResources AS r ON r.ResourceID = o.ResourceID
  JOIN Project         AS p ON p.ProjectID  = r.ProjectID
  LEFT JOIN InitialReport AS i ON i.EquipmentID = q.EquipmentID
 WHERE q.DamagesStatus IN ('Major', 'Faulty')
 ORDER BY q.EquipmentName;


-- =====================================================================
-- UC2
-- =====================================================================
SELECT r.ResourceName,
       s.CompanyName                                            AS Supplier,
       COUNT(DISTINCT o.OrderID)                                AS Orders,
       (SELECT SUM(o2.Quantity)
          FROM SupplyOrder AS o2
         WHERE o2.ResourceID = r.ResourceID
           AND o2.SupplierID = s.SupplierID)                    AS QuantityOrdered,
       COUNT(q.EquipmentID)                                     AS UnitsTracked,
       COALESCE(SUM(q.DamagesStatus IN ('Major', 'Faulty')), 0) AS UnitsDamaged,
       COALESCE(SUM(i.ApprovalStatus = 'Rejected'), 0)          AS InspectionsRejected
  FROM SupplyOrder AS o
  JOIN SupplyResources AS r ON r.ResourceID = o.ResourceID
  JOIN Supplier        AS s ON s.SupplierID = o.SupplierID
  LEFT JOIN Equipment     AS q ON q.OrderID     = o.OrderID
  LEFT JOIN InitialReport AS i ON i.EquipmentID = q.EquipmentID
 WHERE o.ResourceID IN (
           -- only resources that really have more than one supplier
           SELECT ResourceID
             FROM SupplyOrder
            GROUP BY ResourceID
           HAVING COUNT(DISTINCT SupplierID) > 1
       )
 GROUP BY r.ResourceID, r.ResourceName, s.SupplierID, s.CompanyName
 ORDER BY r.ResourceName, UnitsDamaged, s.CompanyName;


-- =====================================================================
-- UC3
-- =====================================================================
-- Piston Rod PR-0007
SET @equipment_id = 5;

SELECT 'Initial inspection'                      AS EventType,
       i.InspectionDate                          AS EventDate,
       e.FullName                                AS DoneBy,
       i.FindingsSummary                         AS Details,
       i.ApprovalStatus                          AS Outcome
  FROM InitialReport AS i
  JOIN Employee      AS e ON e.EmployeeID = i.InspectorID
 WHERE i.EquipmentID = @equipment_id
UNION ALL
SELECT CONCAT('Maintenance: ', m.MaintenanceType),
       m.MaintenanceDate,
       e.FullName,
       CONCAT(m.ProblemFound, ' -> ', m.WorkDescription),
       m.HealthAfter
  FROM MaintenanceRecord AS m
  JOIN Employee          AS e ON e.EmployeeID = m.EmployeeID
 WHERE m.EquipmentID = @equipment_id
 ORDER BY EventDate;


-- =====================================================================
-- UC4
-- =====================================================================
-- Titanium Blade Blank (currently at version 3), amended by Hassan
SET @resource_id = 1;
SET @engineer_id = 2;

START TRANSACTION;

SELECT t.RecordID, t.VersionNumber
  INTO @parent_id, @parent_version
  FROM TechnicalRecord AS t
 WHERE t.ResourceID = @resource_id
   AND NOT EXISTS (SELECT 1
                     FROM TechnicalRecord AS child
                    WHERE child.ParentRecordID = t.RecordID)
   FOR UPDATE;

INSERT INTO TechnicalRecord
    (ResourceID, ParentRecordID, VersionNumber, SpecificationData, ChangeReason, CreatedByID)
VALUES
    (@resource_id, @parent_id, @parent_version + 1,
     'Root tolerance +/-0.02 mm. Surface roughness Ra 0.4 um. Fatigue limit 650 MPa at 1,000,000 cycles. Shot peening required on the root.',
     'Shot peening added after the external audit of TB-0101.',
     @engineer_id);

COMMIT;

-- Every version is still there, oldest first:
SELECT RecordID, VersionNumber, ParentRecordID, ChangeReason, CreatedAt
  FROM TechnicalRecord
 WHERE ResourceID = @resource_id
 ORDER BY VersionNumber;

-- MUST FAIL (remove "-- " to test):
-- UPDATE TechnicalRecord SET SpecificationData = 'x' WHERE RecordID = 1;
-- ERROR 1644 (45000): Technical records cannot be edited. Create a new version instead.


-- =====================================================================
-- UC5
-- =====================================================================
START TRANSACTION;

-- allowed: fixing the name
UPDATE SupplyResources
   SET ResourceName = 'Titanium Blade Blank (Grade 5)'
 WHERE ResourceID = 1;

SELECT ResourceID, ResourceName, ChemicalComposition
  FROM SupplyResources
 WHERE ResourceID = 1;

ROLLBACK;

-- MUST FAIL (remove "-- " to test):
-- UPDATE SupplyResources SET ChemicalComposition = 'Ti 90%' WHERE ResourceID = 1;
-- ERROR 1644 (45000): Chemical composition is fixed and cannot be changed.


-- =====================================================================
-- UC6
-- =====================================================================
-- Blade Blank TB-0101, sent by Kevin to Farid Osman
SET @faulty_equipment = 3;
SET @sender_id        = 1;
SET @auditor_id       = 7;

START TRANSACTION;

SELECT t.RecordID, t.SpecificationData
  INTO @record_id, @spec
  FROM Equipment AS q
  JOIN SupplyOrder     AS o ON o.OrderID    = q.OrderID
  JOIN TechnicalRecord AS t ON t.ResourceID = o.ResourceID
 WHERE q.EquipmentID = @faulty_equipment
   AND NOT EXISTS (SELECT 1
                     FROM TechnicalRecord AS child
                    WHERE child.ParentRecordID = t.RecordID);

INSERT INTO ExternalAuditExport
    (RecordID, AuditorID, ExportedByID, ClearanceStatus, FileHash)
VALUES
    (@record_id, @auditor_id, @sender_id, 'Shared',
     SHA2(CONCAT_WS('|', @record_id, @spec, NOW()), 256));

COMMIT;

-- Check the new export
SELECT ExportID, RecordID, AuditorID, ExportedByID, ClearanceStatus, LENGTH(FileHash) AS HashLength
  FROM ExternalAuditExport
 WHERE ExportID = LAST_INSERT_ID();

-- Sending a file to an internal employee (EmployeeID 2 is an engineer)
-- MUST FAIL (remove "-- " to test):
-- INSERT INTO ExternalAuditExport (RecordID, AuditorID, ExportedByID, FileHash)
-- VALUES (1, 2, 1, REPEAT('0', 64));
-- ERROR 1644 (45000): AuditorID must refer to an External Auditor.


-- =====================================================================
-- UC7
-- =====================================================================
SELECT x.ExportID,
       r.ResourceName,
       t.VersionNumber,
       auditor.FullName                       AS Auditor,
       sender.FullName                        AS ExportedBy,
       x.ExportDate,
       DATEDIFF(CURDATE(), x.ExportDate)      AS DaysOut,
       x.ClearanceStatus,
       CASE
           WHEN x.ClearanceStatus = 'Leaked'               THEN 'INVESTIGATE'
           WHEN DATEDIFF(CURDATE(), x.ExportDate) > 30     THEN 'OVERDUE'
           ELSE 'OK'
       END                                    AS Alert
  FROM ExternalAuditExport AS x
  JOIN TechnicalRecord AS t       ON t.RecordID          = x.RecordID
  JOIN SupplyResources AS r       ON r.ResourceID        = t.ResourceID
  JOIN Employee        AS auditor ON auditor.EmployeeID  = x.AuditorID
  JOIN Employee        AS sender  ON sender.EmployeeID   = x.ExportedByID
 WHERE x.ClearanceStatus IN ('Shared', 'Leaked')
 ORDER BY x.ExportDate;


-- =====================================================================
-- UC8
-- =====================================================================
SET @export_id = (SELECT MAX(ExportID)
                    FROM ExternalAuditExport
                   WHERE ClearanceStatus = 'Shared');

START TRANSACTION;

UPDATE ExternalAuditExport
   SET ClearanceStatus = 'Cleared',
       ClearDate       = CURDATE()
 WHERE ExportID = @export_id
   AND ClearanceStatus = 'Shared';

COMMIT;

SELECT ExportID, ClearanceStatus, ExportDate, ClearDate
  FROM ExternalAuditExport
 WHERE ExportID = @export_id;

-- No clear date
-- MUST FAIL (remove "-- " to test):
-- UPDATE ExternalAuditExport SET ClearanceStatus = 'Cleared', ClearDate = NULL WHERE ExportID = 1;
-- ERROR 3819 (HY000): Check constraint 'chk_export_cleardate' is violated.

-- Changing the hash would hide tampering
-- MUST FAIL (remove "-- " to test):
-- UPDATE ExternalAuditExport SET FileHash = REPEAT('0', 64) WHERE ExportID = 1;
-- ERROR 1644 (45000): Only the clearance date and status of an export can be changed.


-- =====================================================================
-- UC9
-- =====================================================================
SELECT i.InitialReportID,
       q.EquipmentName,
       s.CompanyName                          AS Supplier,
       e.FullName                             AS Inspector,
       i.InspectionDate,
       DATEDIFF(CURDATE(), i.InspectionDate)  AS DaysWaiting,
       i.ApprovalStatus,
       i.FindingsSummary
  FROM InitialReport AS i
  JOIN Equipment   AS q ON q.EquipmentID = i.EquipmentID
  JOIN SupplyOrder AS o ON o.OrderID     = q.OrderID
  JOIN Supplier    AS s ON s.SupplierID  = o.SupplierID
  JOIN Employee    AS e ON e.EmployeeID  = i.InspectorID
 WHERE i.ApprovalStatus IN ('Pending', 'Rejected')
 ORDER BY i.ApprovalStatus, i.InspectionDate;


-- =====================================================================
-- UC10
-- =====================================================================
-- Nadia Lim
SET @logged_in_auditor = 6;

SELECT x.ExportID,
       CONCAT(r.ResourceName, ' v', t.VersionNumber) AS Record,
       x.ExportDate,
       x.ClearanceStatus
  FROM ExternalAuditExport AS x
  JOIN TechnicalRecord AS t ON t.RecordID   = x.RecordID
  JOIN SupplyResources AS r ON r.ResourceID = t.ResourceID
 WHERE x.AuditorID = @logged_in_auditor
 ORDER BY x.ExportDate;


-- =====================================================================
-- UC11
-- =====================================================================
-- Seal Ring Lot SR-03 (Equipment 6) has just arrived and has no initial
-- report yet. Hui Ming (Engineer) records the inspection.
SET @equipment_id = 6;
SET @inspector_id = 3;

START TRANSACTION;

INSERT INTO InitialReport
    (EquipmentID, InspectorID, InspectionDate, LaserScanURL, DimensionData,
     TestData, QCNotes, FindingsSummary, ApprovalStatus)
VALUES
    (@equipment_id, @inspector_id, '2026-03-20', NULL,
     '42.00 mm inner diameter, 3.50 mm cross-section',
     'Compression set test: 18% after 22 h at 200 C, within the 25% limit.',
     'No surface cracks or flash on the 20 sampled rings.',
     'Lot meets the seal specification.', 'Approved');

COMMIT;

SELECT q.EquipmentID,
       q.EquipmentName,
       s.CompanyName      AS Supplier,
       e.FullName         AS Inspector,
       i.InspectionDate,
       i.DimensionData,
       i.TestData,
       i.ApprovalStatus
  FROM Equipment     AS q
  JOIN SupplyOrder   AS o ON o.OrderID     = q.OrderID
  JOIN Supplier      AS s ON s.SupplierID  = o.SupplierID
  JOIN InitialReport AS i ON i.EquipmentID = q.EquipmentID
  JOIN Employee      AS e ON e.EmployeeID  = i.InspectorID
 WHERE q.EquipmentID = @equipment_id;

-- MUST FAIL: the Scrum Master (EmployeeID 4) is not an Engineer
-- INSERT INTO InitialReport (EquipmentID, InspectorID, InspectionDate, FindingsSummary)
-- VALUES (6, 4, '2026-03-21', 'Second check of the seal lot.');
-- ERROR 1644 (45000): Only an Engineer can be the inspector of an initial report.

-- MUST FAIL: Equipment 6 already has its one initial report
-- INSERT INTO InitialReport (EquipmentID, InspectorID, InspectionDate, FindingsSummary)
-- VALUES (6, 1, '2026-03-21', 'Second check of the seal lot.');
-- ERROR 1062 (23000): Duplicate entry '6' for key 'InitialReport.uq_report_equipment'


-- =====================================================================
-- UC12
-- =====================================================================
-- Blade Blank TB-0002 (Equipment 2) was left at 'Fair' after its repair
-- in April. Kevin (Engineer) does the follow-up service.
SET @equipment_id = 2;
SET @engineer_id  = 1;

START TRANSACTION;

INSERT INTO MaintenanceRecord
    (EquipmentID, EmployeeID, MaintenanceDate, MaintenanceType, PartServiced,
     ProblemFound, WorkDescription, HealthAfter)
VALUES
    (@equipment_id, @engineer_id, '2026-07-15 10:30:00', 'Inspection', 'Blade root surface',
     'Follow-up on the polished handling scratch from April.',
     'Re-measured the blade root and ran a dye penetrant check. No crack found and the root is within tolerance.',
     'Good');

COMMIT;

-- Current health of every component = HealthAfter of its latest job
SELECT q.EquipmentID,
       q.EquipmentName,
       m.MaintenanceDate                            AS LastMaintenance,
       COALESCE(m.HealthAfter, 'No maintenance yet') AS CurrentHealth
  FROM Equipment AS q
  LEFT JOIN MaintenanceRecord AS m
         ON m.MaintenanceID = (SELECT m2.MaintenanceID
                                 FROM MaintenanceRecord AS m2
                                WHERE m2.EquipmentID = q.EquipmentID
                                ORDER BY m2.MaintenanceDate DESC, m2.MaintenanceID DESC
                                LIMIT 1)
 ORDER BY q.EquipmentID;

-- MUST FAIL: the Scrum Master (EmployeeID 4) cannot be assigned to maintenance
-- INSERT INTO MaintenanceRecord (EquipmentID, EmployeeID, MaintenanceDate, MaintenanceType,
--                                ProblemFound, WorkDescription, HealthAfter)
-- VALUES (2, 4, '2026-07-16 09:00:00', 'Inspection', 'Routine check.', 'Visual check only.', 'Good');
-- ERROR 1644 (45000): Only an Engineer can be assigned to maintenance.

-- MUST FAIL: 'Excellent' is not an allowed health value
-- INSERT INTO MaintenanceRecord (EquipmentID, EmployeeID, MaintenanceDate, MaintenanceType,
--                                ProblemFound, WorkDescription, HealthAfter)
-- VALUES (2, 1, '2026-07-16 09:00:00', 'Inspection', 'Routine check.', 'Visual check only.', 'Excellent');
-- ERROR 3819 (HY000): Check constraint 'chk_maintenance_health' is violated.
