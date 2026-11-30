# Task relationship display

The scoped task list resolves each already-authorized task to its case title, surveyor name and the case's asset code and substation when those records exist. Missing linked records leave the ID visible and do not create or modify any data. IT Support sees tasks only when the case and surveyor belong to the same granted scope; details are resolved only for those returned tasks.

The hosted Atlas service still disables the synthetic preview's registration, dispatch and task progress write endpoints. This display does not provide operational dispatch, surveyor authentication, assignment to an asset without a case, or engineering approval. Those functions need their own authorization, workflow and audit review before activation.
