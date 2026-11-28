-- =====================================================================
-- Precision Engineering Sourcing System - triggers
--
-- Business rules from the case study that plain constraints cannot
-- express. Run after 01_schema.sql.
-- =====================================================================

DELIMITER $$

-- ---------------------------------------------------------------------
-- TechnicalRecord: the version chain must be valid.
--   * first version: no parent, VersionNumber = 1
--   * amendment: parent belongs to the same resource and the new
--     VersionNumber is exactly parent version + 1
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_record_check_version
BEFORE INSERT ON TechnicalRecord
FOR EACH ROW
BEGIN
    DECLARE parent_resource INT DEFAULT NULL;
    DECLARE parent_version INT DEFAULT NULL;

    IF NEW.ParentRecordID IS NULL THEN
        IF NEW.VersionNumber <> 1 THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'A technical record without a parent must be version 1.';
        END IF;
    ELSE
        SELECT ResourceID, VersionNumber
          INTO parent_resource, parent_version
          FROM TechnicalRecord
         WHERE RecordID = NEW.ParentRecordID;

        IF parent_resource IS NULL THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'The parent technical record does not exist.';
        END IF;
        IF parent_resource <> NEW.ResourceID THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'A new version must belong to the same resource as its parent.';
        END IF;
        IF NEW.VersionNumber <> parent_version + 1 THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'A new version number must be the parent version plus 1.';
        END IF;
    END IF;
END$$

-- ---------------------------------------------------------------------
-- TechnicalRecord: non-destructive. Old versions can never be changed
-- or removed; an amendment is always a new row.
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_record_no_update
BEFORE UPDATE ON TechnicalRecord
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Technical records cannot be edited. Create a new version instead.';
END$$

CREATE TRIGGER trg_record_no_delete
BEFORE DELETE ON TechnicalRecord
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Technical records cannot be deleted. The version history must stay auditable.';
END$$

-- ---------------------------------------------------------------------
-- SupplyResources: raw material chemical composition never changes.
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_resource_lock_composition
BEFORE UPDATE ON SupplyResources
FOR EACH ROW
BEGIN
    IF NOT (NEW.ChemicalComposition <=> OLD.ChemicalComposition) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Chemical composition is fixed and cannot be changed.';
    END IF;
END$$

-- ---------------------------------------------------------------------
-- InitialReport: only an Engineer can be the inspector.
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_report_inspector_insert
BEFORE INSERT ON InitialReport
FOR EACH ROW
BEGIN
    DECLARE person_role VARCHAR(30) DEFAULT NULL;
    SELECT Role INTO person_role FROM Employee WHERE EmployeeID = NEW.InspectorID;
    IF person_role IS NOT NULL AND person_role <> 'Engineer' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Only an Engineer can be the inspector of an initial report.';
    END IF;
END$$

CREATE TRIGGER trg_report_inspector_update
BEFORE UPDATE ON InitialReport
FOR EACH ROW
BEGIN
    DECLARE person_role VARCHAR(30) DEFAULT NULL;
    SELECT Role INTO person_role FROM Employee WHERE EmployeeID = NEW.InspectorID;
    IF person_role IS NOT NULL AND person_role <> 'Engineer' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Only an Engineer can be the inspector of an initial report.';
    END IF;
END$$

-- ---------------------------------------------------------------------
-- MaintenanceRecord: only an Engineer can be assigned.
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_maintenance_engineer_insert
BEFORE INSERT ON MaintenanceRecord
FOR EACH ROW
BEGIN
    DECLARE person_role VARCHAR(30) DEFAULT NULL;
    SELECT Role INTO person_role FROM Employee WHERE EmployeeID = NEW.EmployeeID;
    IF person_role IS NOT NULL AND person_role <> 'Engineer' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Only an Engineer can be assigned to maintenance.';
    END IF;
END$$

CREATE TRIGGER trg_maintenance_engineer_update
BEFORE UPDATE ON MaintenanceRecord
FOR EACH ROW
BEGIN
    DECLARE person_role VARCHAR(30) DEFAULT NULL;
    SELECT Role INTO person_role FROM Employee WHERE EmployeeID = NEW.EmployeeID;
    IF person_role IS NOT NULL AND person_role <> 'Engineer' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Only an Engineer can be assigned to maintenance.';
    END IF;
END$$

-- ---------------------------------------------------------------------
-- ExternalAuditExport: the receiver must be an External Auditor and the
-- sender must be internal staff.
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_export_check_roles
BEFORE INSERT ON ExternalAuditExport
FOR EACH ROW
BEGIN
    DECLARE auditor_role VARCHAR(30) DEFAULT NULL;
    DECLARE exporter_role VARCHAR(30) DEFAULT NULL;
    SELECT Role INTO auditor_role FROM Employee WHERE EmployeeID = NEW.AuditorID;
    SELECT Role INTO exporter_role FROM Employee WHERE EmployeeID = NEW.ExportedByID;
    IF auditor_role IS NOT NULL AND auditor_role <> 'External Auditor' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'AuditorID must refer to an External Auditor.';
    END IF;
    IF exporter_role = 'External Auditor' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'ExportedByID must refer to an internal employee.';
    END IF;
END$$

-- ---------------------------------------------------------------------
-- ExternalAuditExport: the export log is tamper-resistant. After an
-- export is logged only ClearDate and ClearanceStatus may change.
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_export_lock_fields
BEFORE UPDATE ON ExternalAuditExport
FOR EACH ROW
BEGIN
    IF NEW.RecordID <> OLD.RecordID
       OR NEW.AuditorID <> OLD.AuditorID
       OR NEW.ExportedByID <> OLD.ExportedByID
       OR NEW.ExportDate <> OLD.ExportDate
       OR NEW.FileHash <> OLD.FileHash THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Only the clearance date and status of an export can be changed.';
    END IF;
END$$

-- ---------------------------------------------------------------------
-- InitialReport and MaintenanceRecord: quality records are never
-- deleted, so the inspection and maintenance history stays auditable.
-- A mistake is corrected by editing the record or logging a new job.
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_report_no_delete
BEFORE DELETE ON InitialReport
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Initial reports cannot be deleted. The inspection history must stay auditable.';
END$$

CREATE TRIGGER trg_maintenance_no_delete
BEFORE DELETE ON MaintenanceRecord
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Maintenance records cannot be deleted. The maintenance history must stay auditable.';
END$$

DELIMITER ;
