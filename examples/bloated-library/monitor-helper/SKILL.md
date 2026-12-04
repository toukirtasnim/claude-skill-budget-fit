---
name: monitor-helper
description: Check the monitoring for this service: the alerts that exist, the ones that are missing, and the ones that fire so often nobody reads them. Verify that every alert has an owner, a runbook link, and a severity that matches its impact. Look for the alert that fires weekly and is always ignored: either fix the cause or delete the alert. Confirm that the dashboards show the four signals: latency, traffic, errors, and saturation. Check that the alert thresholds are based on what users feel, not on round numbers. Verify that a new service cannot ship without its alerts and dashboards in place. Report the alerts added by this change, and the ones that should exist but do not. Check that the alerts are tested by triggering them on purpose. Confirm that the dashboards are reviewed regularly, not only during incidents.
---

Check the monitoring for this service and list the missing alerts.
