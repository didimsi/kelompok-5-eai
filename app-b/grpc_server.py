
from concurrent import futures
import grpc

import asset_pb2
import asset_pb2_grpc

from database import SessionLocal
import models


class AssetService(asset_pb2_grpc.AssetServiceServicer):

    def CheckAssetAvailability(self, request, context):
        db = SessionLocal()

        try:
            asset = db.query(models.Asset).filter(
                models.Asset.id == request.asset_id
            ).first()

            if not asset:
                return asset_pb2.AvailabilityResponse(
                    available=False,
                    available_stock=0,
                    message="Alat tidak ditemukan"
                )

            available = asset.available_stock >= request.quantity

            return asset_pb2.AvailabilityResponse(
                available=available,
                available_stock=asset.available_stock,
                message=(
                    "Stok tersedia"
                    if available
                    else "Stok tidak mencukupi"
                )
            )

        finally:
            db.close()


server = grpc.server(
    futures.ThreadPoolExecutor(max_workers=10)
)

asset_pb2_grpc.add_AssetServiceServicer_to_server(
    AssetService(), server
)

server.add_insecure_port("[::]:50051")
server.start()

print("gRPC App B berjalan di port 50051")

server.wait_for_termination()
