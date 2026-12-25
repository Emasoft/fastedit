FROM alpine AS runtime

COPY --from=builder /app /app

CMD ["python"]
