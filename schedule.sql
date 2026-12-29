SELECT t.name AS technician, s.slot, c.name AS customer
FROM repair_demo.schedule s
JOIN repair_demo.technicians t ON (t.run,t.id)=(s.run,s.tech)
JOIN repair_demo.customers c ON (c.run,c.id)=(s.run,s.id)
WHERE s.run=%s AND s.day=CURRENT_DATE+1
ORDER BY t.name,s.slot;
