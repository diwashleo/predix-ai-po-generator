from fastapi import FastAPI

app = FastAPI()

@app.get("/")
async def root():
    return {"message": "Basic app works"}

@app.get("/debug/routes")
async def list_routes():
    routes = []
    for route in app.routes:
        if hasattr(route, "path"):
            routes.append({
                "path": route.path,
                "name": route.name if hasattr(route, "name") else None
            })
    return {"routes": routes}