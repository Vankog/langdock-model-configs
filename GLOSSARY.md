# Langdock model configurations

The project relates the models offered by Langdock to those configured in
VS Code.

## Language

**Model Catalog**: Langdock's listing of available models and their
capabilities, whether viewed live or saved for later use.

**Provider Group**: A named collection in VS Code that supplies the settings
shared by its **Model Entries** for one provider.

**Model Entry**: The configuration for one model within a **Provider Group**.
It is the destination configuration, not the model's record in the **Model Catalog**.

**Chat Model**: A model in the **Model Catalog** that supports a chat
operation. Compatibility for use in VS Code also depends on tool support
and usable token limits.

**Skipped Model**: A valid model in the **Model Catalog** that is not eligible
for a **Model Entry** in a **Sync**. An invalid catalog record is an error,
not a **Skipped Model**.

**Sync**: Bringing one selected **Provider Group**'s **Model Entries** into
agreement with the compatible **Chat Models** in a **Model Catalog**, leaving
unrelated groups alone.
