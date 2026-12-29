CREATE SCHEMA IF NOT EXISTS repair_demo;
SET search_path TO repair_demo;
CREATE TABLE IF NOT EXISTS customers(
 run text, id int, name text NOT NULL, suppressed boolean NOT NULL, PRIMARY KEY(run,id));
CREATE TABLE IF NOT EXISTS technicians(
 run text, id int, name text NOT NULL, PRIMARY KEY(run,id));
CREATE TABLE IF NOT EXISTS visits(
 run text, id int, day date NOT NULL, original_tech int, original_slot text, status text NOT NULL,
 PRIMARY KEY(run,id), UNIQUE(run,id,day), FOREIGN KEY(run,id) REFERENCES customers,
 FOREIGN KEY(run,original_tech) REFERENCES technicians);
CREATE TABLE IF NOT EXISTS responses(
 run text, id int, keypad text NOT NULL, reply text, reason text,
 FOREIGN KEY(run,id) REFERENCES visits);
CREATE TABLE IF NOT EXISTS waiting(
 run text, id int, preferred_slot text, PRIMARY KEY(run,id), FOREIGN KEY(run,id) REFERENCES visits);
CREATE TABLE IF NOT EXISTS schedule(
 run text, id int, day date NOT NULL, tech int NOT NULL,
 slot text NOT NULL CHECK(slot IN ('09-11','11-13','14-16','16-18')),
 PRIMARY KEY(run,id), UNIQUE(run,day,tech,slot),
 FOREIGN KEY(run,id,day) REFERENCES visits(run,id,day), FOREIGN KEY(run,tech) REFERENCES technicians);
