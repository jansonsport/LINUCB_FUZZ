typedef unsigned long count_t;

struct sample {
    count_t count;
    unsigned kind : 3;
};

count_t sample_count(struct sample sample) {
    return sample.count + sample.kind;
}
