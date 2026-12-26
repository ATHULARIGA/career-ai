"""Original practice scenarios. The resume examples are illustrative, never user data."""

ROLE_GUIDES = {
    "python-developer": {
        "entry": (
            "Order API · Python, FastAPI, SQLite",
            "Built an order service that lets a customer retry a timed-out checkout. Tested two simultaneous requests with the same key and confirmed that both returned the same order ID. A second customer using that key received a separate order.",
        ),
        "drill": (
            "Can you tell a retry from a new order?",
            "Customer A sends an order for one book with key K, then sends two books with K. Customer B also uses K. How many orders should exist?",
            "I expect two orders. I would reject the changed quantity for A and keep the original order intact. B has a separate key space. I would verify the quantities and owners in the database because a count of two alone could hide an overwrite.",
        ),
        "role": "Python Developer",
        "resume_title": "Python Developer Resume Examples – FastAPI Project",
        "resume": "Compare two before-and-after resume bullets and a sample FastAPI project entry. Show how you tested checkout retries with pytest and prevented duplicate orders.",
        "focus": "For a first Python role, include one project, the libraries you used and a test someone can repeat. For example, show how a FastAPI checkout handles a retry without creating a second order.",
        "examples": [
            (
                "Built APIs using Python and FastAPI.",
                "Implemented a FastAPI order endpoint that returns the original order ID when a client retries the same request after a timeout.",
                "Record the response bodies and count rows after both calls. State whether the key is scoped to a customer.",
            ),
            (
                "Wrote tests for the backend.",
                "Reproduced a duplicate order with concurrent pytest clients and verified that a unique database constraint kept one row for the shared request key.",
                "Run the test against independent connections. Two consecutive calls alone cannot demonstrate a race.",
            ),
        ],
        "skills": "List FastAPI beside the route, SQL beside the uniqueness rule and pytest beside the reproduction. Mention asyncio only if you can point to where the coroutine yields during I/O.",
        "interview": "What happens if a Python API saves an order but the client times out? Practice explaining safe retries, blocking I/O and data integrity with FastAPI interview questions and sample answers.",
        "questions": [
            (
                "An order commits but the response times out. What should a retry do?",
                "I would scope the idempotency key to the customer and store a payload fingerprint with the order in one transaction. On a repeated key I would compare the fingerprint and return the saved result for a match. A changed payload is a conflict.",
                "What should a second client see while the first transaction is still open?",
            ),
            (
                "Why can an async route slow down unrelated requests?",
                "A blocking HTTP call on the event loop holds up other coroutines. I would reproduce it with a delayed dependency and time an independent health request. Then I would use an async client with a timeout or move the blocking work to a bounded worker pool.",
                "How would you distinguish a saturated database pool from a blocked event loop?",
            ),
            (
                "How would you demonstrate that a retry fix works?",
                "I would pause two requests immediately before insertion and release both together. I would inspect both responses and count committed orders from a fresh connection. Then I would repeat with distinct keys to make sure legitimate orders still succeed.",
                "Which evidence would you keep if the race fails only once in a hundred runs?",
            ),
        ],
    },
    "react-frontend-engineer": {
        "entry": (
            "Search suggestions · React and TypeScript",
            "Built a keyboard-operated search box. Wrote a test that selected a suggestion, cleared the input and delivered an older response. Verified that the list stayed closed and focus remained in the field.",
        ),
        "drill": (
            "What breaks when a search term repeats?",
            "A shopper types a, then ab, then a again. The last request returns first with a new price. The first request finishes next with the old price. Would comparing the response text with the input protect the shopper?",
            "Both requests match a. I would give each edit a new sequence number and accept only the latest response. My test would resolve the requests in reverse order and check that the new price stays visible after each response.",
        ),
        "role": "React Frontend Developer",
        "resume_title": "React Developer Resume Examples – TypeScript Project",
        "resume": "See how to describe a React autocomplete project on your resume. Two bullet rewrites show how you handled stale results and supported keyboard navigation.",
        "focus": "Pick a specific interaction and explain what the user can do after your change. A search box gives you two distinct stories, keeping the right suggestions visible and making them usable from a keyboard.",
        "examples": [
            (
                "Created a reusable React component.",
                "Kept search suggestions aligned with the latest query by discarding out-of-order responses in a React autocomplete component.",
                "Show a test where the response for re arrives after the response for react. Record the final visible options.",
            ),
            (
                "Improved accessibility.",
                "Added arrow-key navigation, Enter selection and Escape dismissal to a combobox while keeping input focus stable.",
                "Run a keyboard-only check and inspect the active option exposed to assistive technology. Avoid claiming full compliance from a single interaction.",
            ),
        ],
        "skills": "Name the state that TypeScript models, the behavior that React manages and the interaction your test exercises. If you mention performance, record device, network conditions and a repeatable metric.",
        "interview_title": "React Frontend Interview Questions and Answers",
        "interview_description": "What happens when search results arrive out of order? Practice three React questions with sample answers and follow-ups on races, focus and rendering.",
        "interview": "For a first React interview, practice explaining how you manage state, handle late responses and keep keyboard focus stable. Use the same autocomplete component to answer all three questions.",
        "questions": [
            (
                "An older search response replaces a newer result. How do you prevent it?",
                "I assign each query a generation number. A response updates state only when its generation still matches. Clearing the field also advances the generation. Cancellation can save work, but the state check still protects against an already resolved response.",
                "What happens when someone types a, then ab, then a again?",
            ),
            (
                "How should a keyboard user select a suggestion?",
                "I would keep focus in the input and move the active option with the arrow keys. The combobox exposes the expanded state and the active option ID. Enter commits the choice. Escape closes the list and clears the active option without unexpectedly moving focus.",
                "What should happen if a new result list removes the active item?",
            ),
            (
                "Typing becomes slow with a long result list. What do you measure first?",
                "I would profile an actual keystroke and separate the time spent filtering from rendering and layout. If filtering dominates, I would reduce repeated work. If mounting thousands of rows dominates, I would limit the visible list and recheck keyboard access.",
                "How would you verify that the active option still exists in the DOM?",
            ),
        ],
    },
    "data-scientist": {
        "entry": (
            "Next-day demand forecast · Python and pandas",
            "Compared a demand model with a same-weekday forecast on four weeks of unseen sales. Reported mean absolute error by store and flagged stores where the baseline won. Added a test that changes future sales and checks earlier predictions for leakage.",
        ),
        "drill": (
            "Would you release the new forecast?",
            "On the same day, a small store and a large store have baseline absolute errors of 12 and 8 units. The new model misses by 4 and 12 units respectively. The large store pays three times as much per unit of error. Which forecast wins?",
            "Mean absolute error falls from 10 to 8 units. With costs of 1 and 3 per unit, the baseline costs 12 + 24 = 36 and the model costs 4 + 36 = 40. I would keep the baseline for now and compare costs over more days before switching.",
        ),
        "role": "Data Scientist",
        "resume": "Write data scientist resume bullets with an explicit forecasting baseline, a time-based evaluation split and a leakage check. See two worked rewrites.",
        "focus": "Explain what was predicted, how far ahead and what information was available then. A model score on its own leaves the reader guessing whether the experiment resembled the decision.",
        "examples": [
            (
                "Built a machine learning model for sales.",
                "Evaluated next-day sales forecasts over four held-out weeks against a same-weekday baseline and reported absolute error by store.",
                "Keep the cutoff date, forecast horizon and a table of paired errors on the same store-days. Say how you treated closed stores.",
            ),
            (
                "Improved data quality with pandas.",
                "Removed future sales from rolling demand features by shifting each store series before aggregation and adding a cutoff test.",
                "Change a future sale and rerun the feature step. Earlier feature rows should be identical.",
            ),
        ],
        "skills": "Tie pandas to a grouped transformation and the model library to a named estimator. Include the metric and evaluation protocol before listing additional frameworks. Only claim savings if a downstream decision was measured.",
        "interview": "Work through data scientist interview questions on time-series leakage, baseline selection and forecast errors with small numerical examples.",
        "questions": [
            (
                "Why use a time split instead of a random one for demand forecasting?",
                "A random split can put later sales into training for an earlier forecast. I would reserve the last four weeks, simulate each prediction date and recreate features using information available before that date. I would keep model selection inside the earlier period.",
                "How would you handle a label that arrives two days late?",
            ),
            (
                "Your model has a mean absolute error of 8. Is that useful?",
                "I need the units, horizon and baseline. If the prior-week forecast misses by 10 units on the same rows, the reduction is 2 units or 20%. I would also inspect high-volume stores and the cost of underpredicting before recommending deployment.",
                "Could the mean improve while the busiest store gets worse?",
            ),
            (
                "How would you test a seven-day rolling feature for leakage?",
                "I would choose a cutoff, overwrite the target on and after that date and rebuild the data. Features used for the cutoff forecast must stay fixed. I would also check that each window starts over at a new store and that missing dates are handled explicitly.",
                "What changes when all seven future days are forecast at once?",
            ),
        ],
    },
    "devops-engineer": {
        "entry": (
            "Release recovery drill · Docker and Kubernetes",
            "Simulated a broken deployment in a local cluster. Traced a failed readiness check to the wrong port, restored the previous image and verified the serving version from a client. Documented the rollback steps and the timestamps needed to repeat the drill.",
        ),
        "drill": (
            "Which timestamp proves recovery?",
            "A probe fails at 10:00:00. Rollback starts at 10:00:20. An old replica returns HTTP 200 at 10:00:25. The first verified response from a replacement pod arrives at 10:00:50. What duration would you report?",
            "The drill took 50 seconds from detection to a verified replacement response, including 30 seconds after rollback began. I would keep the pod ID and image digest with the response. The earlier 200 shows that some traffic succeeded, so these timestamps alone cannot establish downtime.",
        ),
        "role": "DevOps Engineer",
        "resume_title": "DevOps Engineer Resume Examples – Kubernetes",
        "resume": "Turn a local Kubernetes rollback drill into two clear resume bullets. See a sample project entry and the evidence to keep for readiness and recovery claims.",
        "focus": "Make the environment clear before quoting reliability results. A controlled local deployment can demonstrate a good release decision if the failure signal, corrective action and verification are specific.",
        "examples": [
            (
                "Worked on CI/CD and Kubernetes.",
                "Configured a readiness probe for a containerized API and demonstrated that a release with a broken dependency received no service traffic in a local cluster.",
                "Capture pod readiness, service endpoints and responses from a test client during the rollout. Keep the cluster configuration with the test.",
            ),
            (
                "Improved uptime.",
                "Rehearsed a rollback to a known image digest and recorded the interval from the first failed probe to a successful request on the restored release.",
                "Timestamp both events on the same clock. Label the result as drill recovery time and avoid extrapolating annual availability.",
            ),
        ],
        "skills": "Connect Docker to the image, Kubernetes to traffic eligibility and the CI tool to a specific release check. If you used Terraform, name the resource it manages and how you inspected the planned change.",
        "interview": "Rehearse DevOps and cloud interview questions about failed rollouts, readiness checks, rollback decisions and evidence of recovery.",
        "questions": [
            (
                "A pod is running but traffic never reaches it. Where do you look?",
                "I would inspect readiness conditions, recent events and the service endpoint list. A running process can still fail its readiness check. I would compare the probe path and port with a direct request and check that the service selector matches the pod labels.",
                "Which finding would make you inspect routing outside the cluster?",
            ),
            (
                "When would you pause a rollout instead of immediately rolling back?",
                "If old replicas still serve traffic within the error budget, I can pause the rollout and preserve evidence. If requests are failing, I would prioritize a known safe version after checking schema compatibility. I would verify recovery from the client side as well as the dashboard.",
                "What if the latest release has already written an incompatible schema?",
            ),
            (
                "How do you time a recovery drill?",
                "I define the start and end before the drill, capture the first failure and record when representative requests succeed again. I also report when failures were detected and when rollback began. That separates alerting delay from deployment time.",
                "How could one healthy old replica make this measurement misleading?",
            ),
        ],
    },
    "java-backend-developer": {
        "entry": (
            "Cinema reservations · Java, Spring Boot and PostgreSQL",
            "Built a seat booking endpoint and tested two clients competing for seat B4. Verified one successful reservation and one HTTP 409 response. Confirmed that another screening could still sell B4 and that only committed bookings generated confirmation events.",
        ),
        "drill": (
            "Where should a booking conflict be handled?",
            "A Spring service calls save and returns a booking. The unique constraint fails when the transaction commits, after the method body has finished. Why did the catch block around save miss the error?",
            "The database may see the insert only during a flush. I would let the transaction roll back and handle the exception outside the transactional service. I would map the seat constraint to HTTP 409 and test a different constraint violation to ensure it cannot be mistaken for a sold seat.",
        ),
        "role": "Java Backend Developer",
        "resume_title": "Java Backend Resume Examples – Spring Boot",
        "resume": "See two before-and-after Java resume bullets and a Spring Boot project entry. Show how you prevented double bookings with PostgreSQL and tested them with JUnit.",
        "focus": "Use a business rule to organize your backend experience. For example, a screening can sell each seat once. Show where you enforced that rule and how a second client sees a conflict.",
        "examples": [
            (
                "Used Java, Spring and databases.",
                "Enforced one confirmed booking per screening and seat with a PostgreSQL constraint and mapped duplicate reservations to an HTTP conflict in Spring Boot.",
                "Include a migration and an example response. Check that the same seat remains bookable for another screening.",
            ),
            (
                "Added JUnit tests.",
                "Built a JUnit integration test that releases two independent reservation requests together and checks the committed booking count after both finish.",
                "Save the results for the contested case and a control case with different seats. Verify the table through a separate connection.",
            ),
        ],
        "skills": "Place Java collections in the context of your domain types and Spring transactions beside the writes they protect. List Testcontainers only if the integration test starts the real database through it.",
        "interview_title": "Java Backend Interview Questions – Spring Boot",
        "interview_description": "Can two customers book the same seat? Work through three Java backend questions with sample answers on Spring transactions, constraints and concurrency tests.",
        "interview": "Practice Java backend interview questions on double bookings, Spring transactions and concurrent database tests with sample reasoning and follow-ups.",
        "questions": [
            (
                "Why can two servers reserve the same seat after checking availability?",
                "Both reads can finish before either write commits. I would make the pair of screening and seat unique in the shared database. I would translate a violation of that specific constraint into a conflict and keep unrelated database errors separate.",
                "Why would synchronizing a Java method on one instance be insufficient?",
            ),
            (
                "How do you avoid sending confirmations for rolled-back bookings?",
                "I would write the booking and an outbox record in one transaction. A worker reads committed events and sends each confirmation with a stable event ID. A failure before commit leaves neither record. A failure after sending requires duplicate handling.",
                "What happens if the worker crashes before acknowledging delivery?",
            ),
            (
                "How would you test the race without arbitrary delays?",
                "I would use two workers with independent transactions and a barrier before the contested insert. After releasing them I would wait for both commits or failures, inspect the responses and count rows in a fresh transaction. A timeout prevents a broken test hanging indefinitely.",
                "How would you distinguish a lock timeout from an expected uniqueness conflict?",
            ),
        ],
    },
    "data-engineer": {
        "entry": (
            "Daily sales pipeline · SQL and Python",
            "Built a daily load that kept sales at 65 after a duplicate delivery and revised the original day to 60 after a correction. Compared event IDs and amounts after a full rebuild to verify that the incremental load produced the same rows.",
        ),
        "drill": (
            "How can a backfill count a sale twice?",
            "Event A originally contributes 40 to Monday. A correction moves it to Tuesday at 35. Monday also has a sale of 25. A job rebuilds Tuesday only. What will the report show?",
            "Monday still shows 65 and Tuesday shows 35, giving 100 instead of 60. I would identify both affected dates from the old and new versions, rebuild them from the latest events and publish them together. A check across both dates should find A once, on Tuesday.",
        ),
        "role": "Data Engineer",
        "resume_title": "Data Engineer Resume Examples – SQL and Python ETL",
        "resume": "Rewrite vague ETL resume bullets with a sample SQL sales pipeline. See how to describe duplicate files, late corrections and data quality checks.",
        "focus": "Describe your ETL project by naming the source, what each output row represents and how you checked the result. For a daily sales pipeline, show how rerunning a file avoids double counting and how you reconcile a correction.",
        "examples": [
            (
                "Created ETL pipelines.",
                "Built a version-aware SQL load that ignored a replayed sale and applied a late correction to the original sales date.",
                "Show event IDs, versions and delivery dates. Record the total before replay, after replay and after the correction.",
            ),
            (
                "Monitored data quality.",
                "Added a reconciliation step that compared event keys and amounts before publishing a rebuilt sales partition, catching a missing row masked by an equal duplicate.",
                "Keep an example where the total matches despite different keys. Explain whether publication stops or an alert is raised.",
            ),
        ],
        "skills": "Pair SQL window functions with the business key and tie-break rule. Describe the scheduling tool through the task dependency or recovery policy you configured. Measure throughput on a named dataset before citing a rate.",
        "interview_title": "Data Engineer Interview Questions – ETL Scenarios",
        "interview_description": "How can a backfill count a sale twice? Practice three data engineering questions with sample answers on pipeline reruns, late events and reconciliation.",
        "interview": "How do you rerun a sales pipeline without counting a sale twice? Track each event by ID, apply its latest correction and reconcile the affected days. Practice those decisions in three ETL interview questions.",
        "questions": [
            (
                "A file arrives twice and then an older sale changes. Which records win?",
                "I would preserve each delivery and select the highest source version per event. Replaying a 40 sale alongside a 25 sale leaves 65. A new version replacing 40 with 35 changes the original day to 60. Conflicting values at the same version go to review.",
                "How should a deletion be represented so replaying an old file cannot restore it?",
            ),
            (
                "Where would you restart after a warehouse job fails halfway?",
                "I would inspect the last committed partition and the input manifest. If only staging finished, I would validate staged keys and rebuild the affected partition before an atomic publish. I would advance the checkpoint after publication and design for a repeat if that checkpoint write fails.",
                "Can a reader observe a partially replaced partition?",
            ),
            (
                "The total matches the source. What else can be wrong?",
                "A missing 20 sale and an extra 20 sale cancel each other. I would compare distinct keys in both directions, verify row counts per key and compare amounts for matched versions. I would separate late arrivals from unexplained losses using a common cutoff.",
                "How would you limit this check to the partitions touched by a backfill?",
            ),
        ],
    },
    "data-analyst": {
        "entry": (
            "Checkout conversion analysis · SQL and Excel",
            "Investigated a simulated checkout decline from 18% to 12%. Reweighted the second week using the first week’s device mix and recovered 18%. Recommended checking campaign traffic before changing the checkout flow.",
        ),
        "drill": (
            "How much of the drop came from mobile?",
            "In week one, 16 of 80 desktop sessions and 2 of 20 mobile sessions converted. In week two, 4 of 20 desktop sessions and 4 of 80 mobile sessions converted. How would you explain the change?",
            "The new total is 8%. Holding the original device rates fixed at 20% and 10%, the new mix alone would give 12%. That accounts for six percentage points. The mobile rate fell from 10% to 5% across 80 sessions, accounting for the remaining four points.",
        ),
        "role": "Data Analyst",
        "resume": "Write data analyst resume bullets that connect SQL and dashboard work to a decision. Use a worked example of a six-point change in conversion.",
        "focus": "A good analysis bullet tells the reader which decision was in question, how the metric was defined and what changed after segmentation. Keep the distinction between a measured result and a recommendation.",
        "examples": [
            (
                "Made a conversion dashboard.",
                "Reconciled a six-percentage-point checkout conversion drop to a shift in device mix by comparing weekly session counts and within-device rates in SQL.",
                "Keep the four device-week rows and a calculation with the first week’s weights. Label the exercise as simulated if you used the portfolio data.",
            ),
            (
                "Cleaned data in Excel.",
                "Checked a session-level SQL report against an independent pivot table and found that repeat purchases inflated the conversion numerator.",
                "Include a two-order session in the fixture. Show that it contributes one converted session and two orders.",
            ),
        ],
        "skills": "Describe the join, the aggregation level and the dashboard filter that a reviewer can reproduce. A rate moving from 18% to 12% falls six percentage points, or one third relative to its starting value.",
        "interview": "Prepare for data analyst interviews with SQL joins, weighted conversion rates and stakeholder decisions. Calculate a traffic-mix effect by hand.",
        "questions": [
            (
                "Conversion fell from 18% to 12%. Did checkout get worse?",
                "I would check rates by device. At 20% desktop and 10% mobile, an 80% desktop mix gives 18% overall. A 20% desktop mix gives 12% with both rates unchanged. The mix explains the arithmetic. I would investigate why traffic shifted before changing checkout.",
                "What would you compare if mobile conversion also declined?",
            ),
            (
                "How would you count converted sessions from an orders table?",
                "I would start with eligible sessions and reduce completed orders to one flag per session. A left join preserves sessions without purchases. I would divide the sum of flags by the session count and return an undefined rate for a zero denominator.",
                "Where would you put a filter on completed orders so zero-order sessions survive?",
            ),
            (
                "A stakeholder wants to cancel a mobile campaign. What would you present?",
                "I would show device volumes, conversion and acquisition costs alongside the total. A lower combined rate can coexist with profitable new customers. I would ask for a holdout or another credible comparison before attributing incremental revenue to the campaign.",
                "Which decision would change if average order value doubled on mobile?",
            ),
        ],
    },
}
