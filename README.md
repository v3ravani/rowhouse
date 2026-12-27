# Rowhouse

**Your data, in perspective.**

Rowhouse is an AI-powered data analytics workspace for uploading CSV and Excel datasets, profiling structure and quality, exploring rows, building interactive charts, cleaning data with version history, asking natural-language questions powered by Adaption, and exporting results.

## Architecture

```
React + TypeScript
        |
        v
FastAPI REST API
        |
        +---- Project Service
        +---- Dataset Service
        +---- Analytics Engine
        +---- Profiling Engine
        +---- Cleaning Engine
        +---- Chart Service
        +---- Adaption Service -> Adaption API
        +---- SQLAlchemy -> SQLite
        +---- Local Dataset Storage
```

## Status

Active development — foundation stage complete. Documentation and screenshots will be updated as features land.

## License

MIT — see [LICENSE](LICENSE).
