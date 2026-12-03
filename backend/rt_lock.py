from threading import RLock

# Serialize native solver access and protect the mutable cached scene.
rt_lock = RLock()
