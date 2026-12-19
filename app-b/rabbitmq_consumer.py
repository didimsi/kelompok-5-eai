
from database import Base, engine

from rabbitmq_reliability import start_reliable_consumer
from loan_workflow import process_loan_request

import models


Base.metadata.create_all(bind=engine)


if __name__ == "__main__":

    start_reliable_consumer(
        queue_name="loan_events",
        handler=process_loan_request
    )
