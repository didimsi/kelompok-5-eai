import os

import grpc
import asset_pb2
import asset_pb2_grpc


def check_asset_availability(asset_id, quantity):
    try:
        with grpc.insecure_channel(os.getenv("GRPC_TARGET", "localhost:50051")) as channel:
            stub = asset_pb2_grpc.AssetServiceStub(channel)

            request = asset_pb2.AvailabilityRequest(
                asset_id=asset_id,
                quantity=quantity
            )

            response = stub.CheckAssetAvailability(
                request,
                timeout=5
            )

            return {
                "available": response.available,
                "available_stock": response.available_stock,
                "message": response.message
            }

    except grpc.RpcError as error:
        return {
            "available": False,
            "available_stock": 0,
            "message": f"gRPC error: {error.details()}"
        }
