import os
import json
import uuid
from io import BytesIO
import xlsxwriter

def create_dynamic_excel_file(all_rows, types, output_directory=None):
    assumed_device_serial_id = None
    output = BytesIO()
    workbook = xlsxwriter.Workbook(output)

    if "RAW_DATA" in types:
        monitor_worksheet = workbook.add_worksheet(name='Monitor')
        monitor_headers = ["serial_id","device_id","product_type","record_time","received",
                           "record_time_epoch","received_epoch","type","tag","data"]
        for index, header in enumerate(monitor_headers):
            monitor_worksheet.write(0, index, header)

    if "EVENT" in types:
        event_worksheet = workbook.add_worksheet(name='Event')
        event_headers = ["serial_id","device_id","product_type","record_time","received",
                         "record_time_epoch","received_epoch","type","tag","data"]
        for index, header in enumerate(event_headers):
            event_worksheet.write(0, index, header)

    if "STATUS" in types:
        status_worksheet = workbook.add_worksheet(name='Status')
        status_headers = ["serial_id","device_id","product_type","record_time","received",
                          "record_time_epoch","received_epoch","type","tag","value"]
        for index, header in enumerate(status_headers):
            status_worksheet.write(0, index, header)

    dynamic_monitor_headers = []
    monitor_row_pos = event_row_pos = status_row_pos = 1

    for row in all_rows:
        column_pos = 0
        if row['type'] == 'RAW_DATA':
            row_pos = monitor_row_pos
        elif row['type'] == 'EVENT':
            row_pos = event_row_pos
        elif row['type'] == 'STATUS':
            row_pos = status_row_pos
        else:
            raise Exception('Unknown data packet.')

        for header in row:
            value = row[header]
            try:
                value = int(float(value)) if int(float(value)) == float(value) else float(value)
            except:
                try:
                    if header == 'data':
                        try:
                            value = json.loads(value['value'])
                        except:
                            value = value['value']
                    value = json.dumps(value)
                    if value.startswith('"') and value.endswith('"'):
                        value = value[1:-1]
                except:
                    pass

            if row['type'] == 'RAW_DATA' and 'RAW_DATA' in types:
                if header == 'data':
                    try:
                        value = json.loads(value)
                        for sub_row_index, row_object in enumerate(value):
                            if sub_row_index != 0:
                                monitor_row_pos += 1
                                row_pos = monitor_row_pos
                            for sub_index, (row_object_key, row_object_value) in enumerate(row_object.items()):
                                if sub_index != 0:
                                    sub_column_pos = 0
                                    for sub_header in row:
                                        sub_value = row[sub_header]
                                        if sub_header == 'data': continue
                                        try:
                                            sub_value = int(float(sub_value)) if int(float(sub_value)) == float(sub_value) else float(sub_value)
                                        except:
                                            try:
                                                sub_value = json.dumps(sub_value)
                                                if sub_value.startswith('"') and sub_value.endswith('"'):
                                                    sub_value = sub_value[1:-1]
                                            except:
                                                pass
                                        monitor_worksheet.write(row_pos, sub_column_pos, sub_value)
                                        sub_column_pos += 1
                                if row_object_key not in dynamic_monitor_headers:
                                    dynamic_monitor_headers.append(row_object_key)
                                    dynamic_column_pos = len(monitor_headers)+dynamic_monitor_headers.index(row_object_key)
                                    monitor_worksheet.write(0, dynamic_column_pos, row_object_key)
                                dynamic_column_pos = len(monitor_headers)+dynamic_monitor_headers.index(row_object_key)
                                monitor_worksheet.write(row_pos, dynamic_column_pos, row_object_value)
                    except:
                        monitor_worksheet.write(row_pos, column_pos, value)
                else:
                    try:
                        if header == 'serial_id':
                            assumed_device_serial_id = value
                    except:
                        pass
                    monitor_worksheet.write(row_pos, column_pos, value)
            elif row['type'] == 'EVENT' and 'EVENT' in types:
                event_worksheet.write(row_pos, column_pos, value)
            elif row['type'] == 'STATUS' and 'STATUS' in types:
                status_worksheet.write(row_pos, column_pos, value)
            column_pos += 1

        if row['type'] == 'RAW_DATA': monitor_row_pos += 1
        elif row['type'] == 'EVENT': event_row_pos += 1
        elif row['type'] == 'STATUS': status_row_pos += 1

    workbook.close()
    output.seek(0)

    if assumed_device_serial_id is not None:
        filename = assumed_device_serial_id + "_monitor_load_" + str(uuid.uuid4()) + ".xlsx"
    else:
        filename = "monitor_load_" + str(uuid.uuid4()) + ".xlsx"

    output_path = os.path.join(output_directory or os.getcwd(), filename)
    with open(output_path, 'wb') as f:
        f.write(output.read())
    print(f"Excel file saved as: {output_path}")
    return output_path


def main():
    json_files = [f for f in os.listdir('.') if f.endswith('.json')]
    for json_file_path in json_files:
        try:
            with open(json_file_path, 'r') as json_file:
                all_rows = json.load(json_file)
            print(f"Creating excel file for {json_file_path}.")
            create_dynamic_excel_file(all_rows, ["STATUS", "EVENT", "RAW_DATA"])
        except Exception as e:
            print(f"Error creating excel file: {e}")


if __name__ == "__main__":
    main()
