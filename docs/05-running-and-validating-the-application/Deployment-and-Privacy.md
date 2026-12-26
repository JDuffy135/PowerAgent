# Deployment and privacy

[Table of contents](../../Table-of-Contents.md) · [MVP scope](../01-product-and-user-experience/MVP-Scope.md) · Running and validating the application · 13 of 14

The owner starts PowerAgent on the Ubuntu PC when needed and shuts it down between sessions. While it is running, the lifter can open it on the Mac over the home network, upload a year of notes, pause review, and pick up on either computer after the next start. Independent accounts share the installation and its model configuration while keeping separate histories.

## Where the application runs

The Ubuntu PC hosts the web application, coordinates imports and Chat, and supplies the calendar used for dates and age. The browser connects to one application address. PostgreSQL runs on the same PC by default and can move to a separate machine. The operator and analyst can use the same local model, different local models, or individually configured hosted models.

```mermaid
flowchart TB
    mac["Mac browser"] -->|HTTPS| web
    pc["Ubuntu browser"] -->|HTTPS| web
    subgraph ubuntu["Ubuntu PC"]
        web["HTTPS entry point"] --> app["Web application and API"]
        app --> worker["Import and Chat workflows"]
        worker --> local["Local models and embeddings"]
        app --> files["Private temporary uploads"]
        worker --> files
    end
    app --> db[("One active SQL database on Ubuntu or a separate machine")]
    worker --> db
    worker -->|Only for configured hosted roles| hosted["Optional hosted provider"]
```

### Recommended installation

| Component | Responsibility |
| --- | --- |
| Caddy | Serve the browser application and forward API traffic over one HTTPS origin. |
| React and TypeScript | Provide the same browser interface on the Mac and Ubuntu PC. Bundle the assets needed for local operation. |
| Python and FastAPI | Authenticate requests and enforce the shared record, analytics, and memory rules. |
| LangGraph workflows | Run [import review and conversation](../04-analysis-and-conversation/Assistant-Workflows.md#workflow-state-and-recovery) independently. Keep waiting steps durable so a paused review holds no model resources. |
| PostgreSQL and pgvector | Keep account data, accepted records, review decisions, conversations, and workflow checkpoints together. Use [PostgreSQL text and vector search](https://github.com/pgvector/pgvector#hybrid-search) for retrieval. |
| Ollama | Serve local inference on the Ubuntu PC. Keep operator, analyst, and embedding model identifiers separately configurable. |

Use Docker Compose to describe the application, proxy, worker, and optional local database. Keep database files, private upload storage, and certificate state outside disposable containers. A host-managed model runtime can reuse models already installed on Ubuntu. Give only the services that require it access to that runtime.

Keep a record of application, database, extension, and model versions. Choose model sizes after checking the target PC’s available memory and actual performance on the import and annual analysis examples. The design assumes no particular GPU. When resources are limited, queue inference requests and show progress while keeping manual entry, charts, and saved history usable.

## Browser access and network boundaries

Limit browser access to the Ubuntu PC and permitted devices on the same private home network. Give the host a stable local name or reserved address. Away-from-home access and public hosting are outside the MVP. This restriction applies to incoming browser connections. The backend can still contact a hosted provider configured for a model role.

- Expose only the application’s HTTPS entry point to permitted client devices. Do not publish database, worker, model, debugging, or administration ports to browsers. When using containers, verify actual port exposure against [Docker’s firewall behavior on Ubuntu](https://docs.docker.com/engine/network/packet-filtering-firewalls/#docker-and-ufw).
- Use a certificate valid for the address the browsers open. For [Caddy local HTTPS](https://caddyserver.com/docs/automatic-https#local-https), establish trust in the local certificate authority on both computers. Keep its private key on the host. The connection must work without bypassing a browser certificate warning.
- Select a plain-text file on the Mac and submit its contents over the authenticated connection. The Ubuntu host needs no access to the Mac filesystem or shared folder. The user’s original file stays untouched.
- The Ubuntu PC must be running and reachable for the browser to use the app. If it sleeps or disconnects, show the interruption and preserve the distinction between unsaved work and a confirmed save. Reconnect using the original request ID before offering a retry.

### What local operation means

After initial installation and model downloads, disconnecting the installation from the public internet must still allow sign-in, forms, file import, semantic search, calculations, Chat, and resuming paused imports with locally configured components. Keep required client assets, embeddings, and workflow state local. A database on a second private machine still requires that network connection.

Disable external tracing, prompt logging services, hosted analytics, and automatic hosted fallback in the local configuration. Where Ollama serves the local roles, use its [local-only configuration](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features). A hosted analyst, if selected, is a separate configured route through the backend.

## Accounts and sign-in

Registration requires a single-use invitation issued by the installation owner on Ubuntu. This applies to the first account and every additional lifter or test account. Each invited lifter chooses a local username and password in the browser. Consume the invitation when account creation succeeds. No email service or external identity provider is required.

Keep credentials separate from the [first-login profile](../02-training-records-and-their-meaning/Profile-and-Body-Tracking.md#account-setup). Require date of birth, gender, height, initial bodyweight, and preferred units to finish setup. Creating an account does not complete that step. A password reset preserves the account ID and all existing records.

| Event | Expected behavior |
| --- | --- |
| Register or change a password | Store a salted Argon2id password hash through a maintained library. Follow [OWASP password storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html). Never store or display a recoverable password. |
| Sign in | Use a generic failure message and throttle repeated failures following [OWASP authentication guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#login-throttling). Issue a fresh server-side session on success. |
| Use the browser | Use an expiring session cookie with Secure, HttpOnly, and SameSite protections. Protect state-changing requests against cross-site request forgery. Keep credentials out of browser storage as described in [OWASP session management guidance](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html). |
| Sign out or expire a session | Invalidate the session, clear the account’s visible content and drafts, and reject delayed responses from the old session. Require sign-in to resume a paused upload. |
| Recover a forgotten password | The owner issues a short-lived, single-use reset code from the Ubuntu host. Let the lifter choose a replacement password and invalidate earlier sessions. |

### What account isolation covers

Derive the active account from the session. Check [ownership](../03-data-entry-and-integrity/Data-Model-and-Units.md#ownership-and-identity) on every record, source link, review item, model request, background job, and search result. Keep personal filters, aliases, embeddings, memories, cached results, and conversations separate. A job that resumes after a restart retains its original owner.

The installation owner manages services, invitations, and model configuration. That responsibility confers no in-app permission to browse another lifter’s history. Anyone administering the underlying host, database, or storage keys is nevertheless trusted with the data they can access. The MVP offers no end-to-end encryption against those administrators.

## Database and configuration

Use one active SQL database for the installation. Point both the application and worker at the same database. Keep the Ubuntu application host’s calendar authoritative regardless of the database machine’s location.

| Setting | Local installation | Separate database machine |
| --- | --- | --- |
| Connection | Private service network or local connection | Private address reachable from the application host |
| Access | Application credentials scoped to required operations | Restrict database access to authorized hosts and roles. Require TLS with certificate and hostname verification, such as PostgreSQL [verify-full](https://www.postgresql.org/docs/current/libpq-ssl.html). |
| Schema and search | Install the required schema and search extension | Validate compatible versions, extension availability, and permissions before switching |
| Availability | Restart services against persistent data | If the database is unreachable, report that state. Never silently create a second empty local history. |

Keep database location, credentials, and each model’s endpoint and name outside application code. Keep database passwords, model-provider keys, session secrets, and storage keys out of the repository, browser bundle, logs, prompts, and source citations. Restrict secret files to the services that need them. [Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/) are one option for passing credentials to containers.

### Moving the database or upgrading the application

1. Record current versions and check the destination schema and extension compatibility. Pause writes and background work at a saved step. Preserve pending import files and their references.
2. **Before a schema migration on existing user data**, the owner must make a manual database copy and preserve any private files needed to resume unfinished imports. Keep the copy protected separately from the working data. Verify the copy by restoring it to isolated storage and checking representative records and any pending review references. Record verification against the source version. If the copy is missing, stale or unusable, leave the original database untouched and postpone migration. Empty or disposable development databases and changes without schema migrations do not require this step.
3. For a move, transfer the existing database to the intended destination while writes are stopped. For an upgrade, apply the required migrations once. Stop on a failed migration and report the issue.
4. Verify account ownership, source links, unit precision, conversations, and an unfinished review. Confirm that the application and worker use the same target before reopening writes. Never allow two writable histories during a move.

## Model access and personal data

### Notices for account holders

During signup, before collecting the personal profile, explain that the owner controls model choices and show whether each role is local or hosted. A suggested notice follows.

> PowerAgent can use local or external AI models. If the installation owner enables a hosted provider, that provider may receive relevant training records, uploaded passages, conversations and profile information, including sensitive details. You can check the active providers and models in the model status view.

When an installation switches from fully local to any hosted role, notify every existing account holder. Show the new role and provider in active sessions and on the next sign-in for absent users. Surface the change before a newly hosted request uses that account’s data, including resumed work. Record notice delivery per account and configuration change. No per-request consent or new profile setting is needed.

The same notice applies when another role is enabled for hosted use or its hosted model changes. The **Model configuration changed** notice names the affected role and model. **Dismiss notice** records delivery for the signed-in account. Other work stays available while the notice is open. Signup verifies the displayed configuration before creating the account.

### Active configuration

The installation owner configures one operator model and one analyst model on Ubuntu. Choose each role independently. All accounts, including test accounts, use that pair. Show each role’s active provider and model in a read-only status view without exposing credentials. The operator [routes requests automatically](../04-analysis-and-conversation/Assistant-Workflows.md#automatic-routing).

| Configuration | What leaves the installation for inference |
| --- | --- |
| Local operator and analyst | Nothing. Keep model calls, embeddings, and search on the private installation. |
| Local operator and hosted analyst | Relevant evidence for questions routed to the analyst, including selected notes, calculations, and applicable personal context. Routine lookups and import interpretation stay local. |
| Hosted operator | Submitted questions and relevant passages or candidate matches needed to interpret them. This can include material from an upload before it enters saved history. |
| Both roles hosted | The relevant inputs for each role. Keep provider credentials on the server. |

The MVP [assumes permission to share all personal data categories](../04-analysis-and-conversation/Assistant-Workflows.md#model-configuration-and-personal-data) with configured models. This includes performance-enhancing drug history when relevant. Send the context needed for the task without a separate consent prompt for each question, upload, or field. Respect the selected upload type, account ownership, forgotten memories, and review rules. Individual sharing controls in Profile are planned after the MVP.

Hosted inference through OpenAI or Anthropic remains optional. If a provider is unavailable, retain verified results and show which part failed. Do not silently switch providers. Explain that deleting a local record cannot guarantee removal of information already sent to an external provider.

PowerAgent's [local model setup](../../README.md#model-configuration-on-ubuntu) supports Ollama generation and embeddings and an optional OpenAI generation route. The bundled Ollama service uses an internal network and an owner-provisioned model volume. PowerAgent checks local-only mode and the selected model's capability before sending input to Ollama. **Model status** reports availability separately from application health and never exposes endpoint URLs or credentials.

## Storage, retention, and diagnostics

| Data | Where it belongs and when to remove it |
| --- | --- |
| Accepted records and supporting material | Keep original quantities, source excerpts, decisions, and corrections with their owning records. Apply [permanent deletion](../03-data-entry-and-integrity/Application-Services.md#permanently-delete-a-record) to dependent data and preserve independently supported records. |
| Temporary uploaded file | Use a private location outside served content, a generated identifier, validated plain text, and a documented size limit that accommodates years of notes. Follow [OWASP file upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html). Keep the file only while needed for processing or resume. Remove the app’s copy on cancellation or completion. |
| Paused imports and unresolved items | Persist review progress across host restarts. After saving, retain the excerpts needed to resolve outstanding items without the full file. Keep pending data outside Trends and factual Chat results. |
| Conversations and memories | Apply [forgetting and conversation deletion](../04-analysis-and-conversation/Search-and-Memory.md#forget-a-conclusion) to current state, summaries, and future assistant context. A readable exchange may survive forgetting a conclusion. |
| Search indexes and caches | Treat them as rebuildable. Check the current owner, source revision, and availability before returning any result. A stale index cannot make removed material eligible again. |
| Operational logs | Record time, operation, non-content request ID, duration, outcome, and error category. Exclude filenames, excerpts, prompts, replies, profile fields, access tokens, and secret values. Apply the same exclusions to proxy, model, and worker logs using [OWASP logging guidance](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude). |

Restrict access to data directories, database storage, and temporary files. Use encrypted storage for persistent personal data. The owner may accept unencrypted storage for a household PC and record that choice. Document how the owner unlocks protected storage after a reboot. If the expected volume is missing, report it and stop before writing to a new, empty directory.

## On-demand operation

The owner can leave PowerAgent off between sessions. No application services or scheduled maintenance need to run during that time. Closing a browser tab leaves the application running on Ubuntu until the owner stops it.

### Start and stop

1. **Start on Ubuntu.** Check that the configured database, schema, and private storage are available before accepting work. Distinguish initial setup from a missing existing database. Report model availability separately so a model outage leaves manual entry, charts, and saved records accessible.
2. **Use either browser.** While the host is reachable, both devices read the same saved state. Persist import decisions as the lifter makes them. Keep pending work separate from accepted records.
3. **Stop on Ubuntu.** Stop accepting new requests. Let active writes commit or roll back, save workflow progress, and stop the app’s workers before stopping an app-managed database. Leave persistent storage in place. Independently managed services can remain available to their other users.
4. **Start again.** Reconnect to the same storage and check interrupted request IDs before retrying. Recheck account ownership and current source revisions when work resumes. Do not automatically save an import, approve a pending change, or rerun an interrupted analysis.

### What survives a restart

| State when the app stops | Next session |
| --- | --- |
| Accepted data and completed conversations | Read the saved records, corrections, profile, settings, messages, and memory controls. Honor prior deletions and forgotten conclusions when rebuilding search. |
| [Paused import](../03-data-entry-and-integrity/Entry-Import-and-Review.md#recovery-and-source-retention) | Resume the same upload at the current review item or summary with individual and grouped decisions intact. Keep required temporary files through downtime. Preserve the captured import weight unit, resolved shared dates, pending matches and staged alias decisions. |
| Interrupted **Save import** | Check the transaction outcome. Show the existing result if committed, otherwise resume review. Never save a partial import or duplicate an entry. |
| Deferred review | Reopen outstanding questions under **Unresolved items** with their retained excerpts. |
| [Interrupted Chat request](../04-analysis-and-conversation/Assistant-Workflows.md#interrupted-chat-requests) | Show the completed answer if available. If generation stopped, show the question and wait for **Retry**. |
| Unsaved form input | Only confirmed saves and explicitly persisted workflow state are guaranteed across shutdown. |

[The setup guide](../../README.md#install-on-ubuntu) gives the start, stop, Mac, encrypted storage and separate database commands. A start compares the database with the one used last time and refuses a different one. Nothing starts automatically after a reboot. When storage is encrypted separately from the system disk, the owner unlocks it before each start.

### Storage loss

Application-managed backups and restoration after disk loss or corruption are outside the MVP. The [manual migration copy](#moving-the-database-or-upgrading-the-application) is a separate upgrade prerequisite. Restart continuity depends on the existing database and private files remaining intact. If that storage is lost, PowerAgent cannot guarantee recovery of the saved history.

## Checks for review

| Scenario | Passing result |
| --- | --- |
| Disconnect the internet after local setup. | The Mac still signs in, uploads, searches by meaning, and requests analysis from the Ubuntu host. No external service is required. |
| Pause on the Mar 16 bench entry in `LiftingNotes2026.txt` and restart Ubuntu. | Resume at the same question without selecting the file again. Earlier decisions survive. The Mac original is unchanged. |
| Import the same file into two accounts. | Corrections, credentials, personal settings, source links, search results, and pending reviews stay separate, including after sign-out and restart. |
| Move the database to another private machine and then disconnect it. | The same records appear after the move. The interruption produces an explicit failure and no replacement history. |
| Use a local operator and a hosted analyst. | A routine Arsenal row lookup stays local. An annual analysis can send relevant evidence to the configured analyst without another permission prompt. |
| Stop PowerAgent overnight and start it again. | Saved history and review progress are available on both computers without any work running overnight. Deleted sources and forgotten conclusions stay excluded from assistant context. |
| Register a test account and try the same invitation again. | Only the first registration succeeds. A host-issued password reset keeps the account’s existing records and invalidates its previous sessions. |
| Attempt a migration on user data with an unverified copy. | Migration waits. A verified copy and preserved pending files allow the upgrade. A normal restart has no copy requirement. |
| Enable a hosted role after two accounts joined a local installation. | The active account and the returning account each see the notice before hosted use. Later requests need no additional sharing prompt. |
| Sign in with two accounts and inspect the model status. | Both show the same operator and analyst choices. Neither account can override them or see provider credentials. |
| Lose the connection after **Save import** commits. | Reconnecting shows the original outcome. No duplicate session, review item, or model request appears. |

[Testing and evaluation](Testing-and-Evaluation.md#corrections-privacy-and-restart) describes how to verify account isolation, local operation, and recovery after a restart.
