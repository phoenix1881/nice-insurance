-- ============================================================
-- NICE Insurance — Security extras for Project Part II
-- ------------------------------------------------------------
-- Adds:
--   1. NTV_PASSWORD_RESET            (token table for /auth/forgot)
--   2. NTV_CUSTOMER_HISTORY          (audit log via triggers)
--   3. NTV_USERS lockout columns     (FAILED_ATTEMPTS, LOCKED_UNTIL)
--   4. AFTER UPDATE / AFTER DELETE   triggers on NTV_CUSTOMER
--   5. Stored procedures             (sp_record_home_payment / sp_record_auto_payment)
--   6. Stored function               (fn_customer_total_premium)
--
-- Safe to re-run: every CREATE is preceded by a DROP IF EXISTS.
-- ============================================================

USE nice_insurance;

-- ── 1) Password-reset token table ────────────────────────────
DROP TABLE IF EXISTS NTV_PASSWORD_RESET;
CREATE TABLE NTV_PASSWORD_RESET (
    RESET_ID    INT          NOT NULL AUTO_INCREMENT,
    USER_ID     INT          NOT NULL,
    TOKEN_HASH  VARCHAR(255) NOT NULL,    -- SHA-256 of the random token; raw token never stored
    CREATED_AT  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    EXPIRES_AT  TIMESTAMP    NOT NULL,
    USED_AT     TIMESTAMP    NULL,        -- single-use guard
    CONSTRAINT NTV_PWRESET_PK   PRIMARY KEY (RESET_ID),
    CONSTRAINT NTV_PWRESET_USER_FK FOREIGN KEY (USER_ID)
        REFERENCES NTV_USERS(USER_ID),
    INDEX idx_pwreset_token (TOKEN_HASH),
    INDEX idx_pwreset_user  (USER_ID, USED_AT)
);

-- ── 2) Customer audit / history table ────────────────────────
DROP TABLE IF EXISTS NTV_CUSTOMER_HISTORY;
CREATE TABLE NTV_CUSTOMER_HISTORY (
    HISTORY_ID     BIGINT       NOT NULL AUTO_INCREMENT,
    CUSTOMER_ID    INT          NOT NULL,
    OPERATION      CHAR(1)      NOT NULL,        -- 'U' update, 'D' delete
    CHANGED_AT     TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHANGED_BY     VARCHAR(255) NULL,            -- application sets via @app_user session var
    -- snapshot of the row BEFORE the change ----
    OLD_FNAME      VARCHAR(100) NULL,
    OLD_LNAME      VARCHAR(50)  NULL,
    OLD_STREET     VARCHAR(100) NULL,
    OLD_CITY       VARCHAR(100) NULL,
    OLD_STATE      VARCHAR(100) NULL,
    OLD_ZIP        VARCHAR(10)  NULL,
    OLD_GENDER     CHAR(1)      NULL,
    OLD_MARITAL    CHAR(1)      NULL,
    OLD_TYPE       CHAR(1)      NULL,
    -- snapshot AFTER the change (NULL on DELETE) -
    NEW_FNAME      VARCHAR(100) NULL,
    NEW_LNAME      VARCHAR(50)  NULL,
    NEW_STREET     VARCHAR(100) NULL,
    NEW_CITY       VARCHAR(100) NULL,
    NEW_STATE      VARCHAR(100) NULL,
    NEW_ZIP        VARCHAR(10)  NULL,
    NEW_GENDER     CHAR(1)      NULL,
    NEW_MARITAL    CHAR(1)      NULL,
    NEW_TYPE       CHAR(1)      NULL,
    CONSTRAINT NTV_CUSTHIST_PK PRIMARY KEY (HISTORY_ID),
    INDEX idx_custhist_customer (CUSTOMER_ID, CHANGED_AT)
);

-- ── 3) Login lockout columns on NTV_USERS ────────────────────
-- Add columns only if they're missing (idempotent).
SET @col_exists := (
    SELECT COUNT(*) FROM information_schema.COLUMNS
     WHERE TABLE_SCHEMA='nice_insurance'
       AND TABLE_NAME='NTV_USERS'
       AND COLUMN_NAME='FAILED_ATTEMPTS');
SET @sql := IF(@col_exists = 0,
    'ALTER TABLE NTV_USERS
        ADD COLUMN FAILED_ATTEMPTS INT       NOT NULL DEFAULT 0,
        ADD COLUMN LOCKED_UNTIL    TIMESTAMP NULL,
        ADD COLUMN LAST_LOGIN_AT   TIMESTAMP NULL',
    'SELECT 1');
PREPARE s FROM @sql; EXECUTE s; DEALLOCATE PREPARE s;

-- ── 4) Audit triggers on NTV_CUSTOMER ────────────────────────
DROP TRIGGER IF EXISTS trg_customer_after_update;
DROP TRIGGER IF EXISTS trg_customer_after_delete;

DELIMITER $$

CREATE TRIGGER trg_customer_after_update
AFTER UPDATE ON NTV_CUSTOMER
FOR EACH ROW
BEGIN
    INSERT INTO NTV_CUSTOMER_HISTORY (
        CUSTOMER_ID, OPERATION, CHANGED_BY,
        OLD_FNAME, OLD_LNAME, OLD_STREET, OLD_CITY, OLD_STATE, OLD_ZIP,
        OLD_GENDER, OLD_MARITAL, OLD_TYPE,
        NEW_FNAME, NEW_LNAME, NEW_STREET, NEW_CITY, NEW_STATE, NEW_ZIP,
        NEW_GENDER, NEW_MARITAL, NEW_TYPE
    ) VALUES (
        OLD.CUSTOMER_ID, 'U', @app_user,
        OLD.CUSTOMER_FNAME, OLD.CUSTOMER_LNAME, OLD.STREET, OLD.CITY,
        OLD.STATE, OLD.ZIP, OLD.CUST_GENDER, OLD.CUST_MARITAL, OLD.CUST_TYPE,
        NEW.CUSTOMER_FNAME, NEW.CUSTOMER_LNAME, NEW.STREET, NEW.CITY,
        NEW.STATE, NEW.ZIP, NEW.CUST_GENDER, NEW.CUST_MARITAL, NEW.CUST_TYPE
    );
END$$

CREATE TRIGGER trg_customer_after_delete
AFTER DELETE ON NTV_CUSTOMER
FOR EACH ROW
BEGIN
    INSERT INTO NTV_CUSTOMER_HISTORY (
        CUSTOMER_ID, OPERATION, CHANGED_BY,
        OLD_FNAME, OLD_LNAME, OLD_STREET, OLD_CITY, OLD_STATE, OLD_ZIP,
        OLD_GENDER, OLD_MARITAL, OLD_TYPE
    ) VALUES (
        OLD.CUSTOMER_ID, 'D', @app_user,
        OLD.CUSTOMER_FNAME, OLD.CUSTOMER_LNAME, OLD.STREET, OLD.CITY,
        OLD.STATE, OLD.ZIP, OLD.CUST_GENDER, OLD.CUST_MARITAL, OLD.CUST_TYPE
    );
END$$

DELIMITER ;

-- ── 5) Stored procedures: atomic payment recording ──────────
DROP PROCEDURE IF EXISTS sp_record_home_payment;
DROP PROCEDURE IF EXISTS sp_record_auto_payment;

DELIMITER $$

CREATE PROCEDURE sp_record_home_payment(
    IN  p_invoice_id INT,
    IN  p_amount     DECIMAL(10,2),
    IN  p_method     VARCHAR(10),
    IN  p_date       DATE,
    OUT p_payment_id INT
)
BEGIN
    DECLARE v_payment_due  DECIMAL(10,2);
    DECLARE v_already_paid DECIMAL(10,2);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    -- Lock the invoice row so concurrent calls can't overpay
    SELECT PAYMENT_DUE INTO v_payment_due
      FROM NTV_HOME_INVOICE
     WHERE INVOICE_ID = p_invoice_id
       FOR UPDATE;

    IF v_payment_due IS NULL THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'sp_record_home_payment: invoice not found';
    END IF;

    SELECT COALESCE(SUM(PAYMENT_AMOUNT), 0) INTO v_already_paid
      FROM NTV_HOME_PAYMENT
     WHERE INVOICE_ID = p_invoice_id;

    IF p_amount <= 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'sp_record_home_payment: amount must be positive';
    END IF;
    IF v_already_paid + p_amount > v_payment_due THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'sp_record_home_payment: payment exceeds amount due';
    END IF;
    IF p_method NOT IN ('PayPal','Credit','Debit','Check') THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'sp_record_home_payment: invalid payment method';
    END IF;

    INSERT INTO NTV_HOME_PAYMENT (PAYMENT_DATE, PAYMENT_AMOUNT, PAYMENT_METHOD, INVOICE_ID)
    VALUES (p_date, p_amount, p_method, p_invoice_id);
    SET p_payment_id = LAST_INSERT_ID();

    COMMIT;
END$$

CREATE PROCEDURE sp_record_auto_payment(
    IN  p_invoice_id INT,
    IN  p_amount     DECIMAL(10,2),
    IN  p_method     VARCHAR(10),
    IN  p_date       DATE,
    OUT p_payment_id INT
)
BEGIN
    DECLARE v_payment_due  DECIMAL(10,2);
    DECLARE v_already_paid DECIMAL(10,2);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    SELECT PAYMENT_DUE INTO v_payment_due
      FROM NTV_AUTO_INVOICE
     WHERE INVOICE_ID = p_invoice_id
       FOR UPDATE;

    IF v_payment_due IS NULL THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'sp_record_auto_payment: invoice not found';
    END IF;

    SELECT COALESCE(SUM(PAYMENT_AMOUNT), 0) INTO v_already_paid
      FROM NTV_AUTO_PAYMENT
     WHERE INVOICE_ID = p_invoice_id;

    IF p_amount <= 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'sp_record_auto_payment: amount must be positive';
    END IF;
    IF v_already_paid + p_amount > v_payment_due THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'sp_record_auto_payment: payment exceeds amount due';
    END IF;
    IF p_method NOT IN ('PayPal','Credit','Debit','Check') THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'sp_record_auto_payment: invalid payment method';
    END IF;

    INSERT INTO NTV_AUTO_PAYMENT (PAYMENT_DATE, PAYMENT_AMOUNT, PAYMENT_METHOD, INVOICE_ID)
    VALUES (p_date, p_amount, p_method, p_invoice_id);
    SET p_payment_id = LAST_INSERT_ID();

    COMMIT;
END$$

DELIMITER ;

-- ── 6) Stored function: total premium for a customer ────────
DROP FUNCTION IF EXISTS fn_customer_total_premium;

DELIMITER $$

CREATE FUNCTION fn_customer_total_premium(p_customer_id INT)
RETURNS DECIMAL(12,2)
DETERMINISTIC
READS SQL DATA
BEGIN
    DECLARE v_total DECIMAL(12,2);
    SELECT COALESCE((SELECT SUM(PREMIUM_AMOUNT)
                       FROM NTV_HOME_POLICY
                      WHERE CUSTOMER_ID = p_customer_id AND STATUS = 'C'), 0)
         + COALESCE((SELECT SUM(AUTO_PREMIUM)
                       FROM NTV_AUTO_POLICY
                      WHERE CUSTOMER_ID = p_customer_id AND STATUS = 'C'), 0)
      INTO v_total;
    RETURN v_total;
END$$

DELIMITER ;

SELECT 'Security DDL applied.' AS status;
